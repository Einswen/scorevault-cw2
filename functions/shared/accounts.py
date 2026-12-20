"""Account tokens and password hashing for the teaching layer."""
import base64
import hashlib
import hmac
import json
import os
import re
import time

from .api import Problem

ITERATIONS = 200_000


def _secret():
    secret = os.environ.get('SESSION_SECRET', '')
    if not secret:
        raise Problem(503, 'Session signing is not configured.')
    return secret.encode()


def hash_password(password):
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt, ITERATIONS)
    return f'pbkdf2${ITERATIONS}${salt.hex()}${digest.hex()}'


def verify_password(password, stored):
    try:
        _, iterations, salt, digest = stored.split('$')
        actual = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), bytes.fromhex(salt), int(iterations))
    except (ValueError, AttributeError):
        return False
    return hmac.compare_digest(actual.hex(), digest)


def _b64(raw):
    return base64.urlsafe_b64encode(raw).decode('ascii').rstrip('=')


def _unb64(text):
    return base64.urlsafe_b64decode(text + '=' * (-len(text) % 4))


def make_token(user, days=30):
    payload = {'uid': user['id'], 'role': user['role'], 'name': user.get('name') or user.get('email'),
               'exp': int(time.time()) + days * 86400}
    body = _b64(json.dumps(payload, separators=(',', ':')).encode('utf-8'))
    signature = hmac.new(_secret(), body.encode('ascii'), hashlib.sha256).hexdigest()
    return body + '.' + signature


def decode_token(token):
    try:
        body, signature = token.split('.', 1)
    except ValueError:
        raise Problem(401, 'Sign in to continue.') from None
    expected = hmac.new(_secret(), body.encode('ascii'), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(signature, expected):
        raise Problem(401, 'Sign in to continue.')
    try:
        payload = json.loads(_unb64(body))
    except (ValueError, json.JSONDecodeError):
        raise Problem(401, 'Sign in to continue.') from None
    if not isinstance(payload, dict) or payload.get('exp', 0) < time.time() or 'uid' not in payload:
        raise Problem(401, 'Your session has expired. Sign in again.')
    return {'id': payload['uid'], 'role': payload.get('role'), 'name': payload.get('name'), 'exp': payload.get('exp')}


def actor(req):
    """Return the signed-in actor (token or legacy studio key) or None."""
    header = req.headers.get('Authorization', '')
    if not header:
        return None
    if not header.startswith('Bearer '):
        raise Problem(401, 'Invalid credentials.')
    token = header[7:]
    teacher_hash = os.environ.get('TEACHER_HASH', '')
    if teacher_hash and hmac.compare_digest(hashlib.sha256(token.encode()).hexdigest(), teacher_hash):
        return {'id': None, 'role': 'teacher', 'name': 'Studio'}
    return decode_token(token)


def require_actor(req, roles=None):
    user = actor(req)
    if not user:
        raise Problem(401, 'Sign in to continue.')
    if roles and user.get('role') not in roles:
        raise Problem(403, 'This action needs a ' + ' or '.join(roles) + ' account.')
    return user


def valid_email(email):
    return bool(re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', email or ''))
