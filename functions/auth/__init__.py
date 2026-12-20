import azure.functions as func

from shared import accounts, classroom
from shared.api import Problem, body, endpoint, response


def users():
    return classroom.records([r for r in classroom.lists('user') if r.get('kind') == 'user'])


def find(email):
    target = (email or '').strip().lower()
    return next((u for u in users() if (u.get('email') or '').lower() == target), None)


def public_user(user):
    return {'id': user['id'], 'name': user.get('name'), 'email': user.get('email'), 'role': user.get('role')}


def handle(req):
    action = req.route_params.get('action')
    if action == 'register' and req.method == 'POST':
        data = body(req)
        email = str(data.get('email') or '').strip().lower()
        name = str(data.get('name') or '').strip()
        role = data.get('role')
        password = data.get('password')
        if not accounts.valid_email(email):
            raise Problem(422, 'Enter a valid email address.')
        if not 2 <= len(name) <= 120:
            raise Problem(422, 'Enter your name.')
        if role not in ('teacher', 'student'):
            raise Problem(422, 'Choose teacher or student.')
        if not isinstance(password, str) or not 8 <= len(password) <= 200:
            raise Problem(422, 'Use a password of at least 8 characters.')
        if find(email):
            raise Problem(409, 'That email already has an account. Sign in instead.')
        result = classroom.create('user', owner_id=None, ref_id=None, status='active', payload={
            'email': email, 'name': name, 'role': role, 'password': accounts.hash_password(password)})
        user = {'id': int(result['id']), 'name': name, 'email': email, 'role': role}
        return response({'token': accounts.make_token(user), 'user': user}, 201)

    if action == 'login' and req.method == 'POST':
        data = body(req)
        email = str(data.get('email') or '').strip().lower()
        password = data.get('password')
        user = find(email)
        if not user or not isinstance(password, str) or not accounts.verify_password(password, user.get('password', '')):
            raise Problem(401, 'Email or password is incorrect.')
        return response({'token': accounts.make_token(user), 'user': public_user(user)})

    if action == 'me' and req.method == 'GET':
        who = accounts.require_actor(req)
        if who.get('id') is None:
            return response({'user': {'id': None, 'name': 'Studio', 'role': 'teacher'}})
        row = classroom.get(who['id'])
        if row.get('kind') != 'user':
            raise Problem(401, 'Account no longer exists. Sign in again.')
        return response({'user': public_user(classroom.record(row))})

    raise Problem(404, 'Unknown account action.')


def main(req: func.HttpRequest) -> func.HttpResponse:
    return endpoint(handle)(req)
