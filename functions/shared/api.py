"""Only the service sees signed Logic App URLs. Clients see the resource path and run ID."""
import hashlib
import hmac
import json
import os
import re
from urllib.parse import urlsplit

import azure.functions as func
import requests


class Problem(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def response(data=None, status=200):
    return func.HttpResponse(json.dumps(data, ensure_ascii=False) if data is not None else None,
                             status_code=status, mimetype='application/json',
                             headers={'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff'})


def body(req):
    try:
        data = req.get_json()
    except (ValueError, TypeError):
        data = None
    if not isinstance(data, dict):
        raise Problem(400, 'Expected a JSON object.')
    return data


def teacher(req):
    auth = req.headers.get('Authorization', '')
    if not auth:
        return False
    expected = os.getenv('TEACHER_HASH', '')
    if not auth.startswith('Bearer ') or not expected or not hmac.compare_digest(
            hashlib.sha256(auth[7:].encode()).hexdigest(), expected):
        raise Problem(401, 'Invalid teacher key.')
    return True


def score_id(value):
    if not re.fullmatch(r'[1-9][0-9]{0,9}', str(value)) or int(value) > 2147483647:
        raise Problem(400, 'Invalid score ID.')
    return int(value)


def call(key, ident=None, payload=None):
    template = os.environ.get(key.upper() + '_URL', '')
    url = re.sub(r'\{id\}|%7Bid%7D', str(ident), template, flags=re.I)
    parts = urlsplit(url)
    if parts.scheme != 'https' or not (parts.hostname or '').endswith('.logic.azure.com'):
        raise Problem(503, 'Workflow is unavailable.')
    method = {'raa': 'GET', 'ria': 'GET', 'cia': 'POST', 'uia': 'PUT', 'dia': 'DELETE', 'vup': 'POST'}[key]
    try:
        r = requests.request(method, url, json=payload, timeout=(8, 70), allow_redirects=False)
        if r.status_code in (400, 404, 409, 422):
            raise Problem(r.status_code, {404: 'Score not found.', 409: 'Media exists or score is busy.'}
                          .get(r.status_code, 'Request was rejected.'))
        expected = {'cia': 201, 'dia': 204}.get(key, 200)
        if r.status_code != expected:
            raise Problem(502, f'{key.upper()} did not complete. Refresh the catalogue and check run history.')
        data = {} if expected == 204 else r.json()
        if not isinstance(data, dict):
            raise Problem(502, 'Unexpected workflow result.')
        trace = {'operation': key.upper(), 'uri': parts._replace(query='', fragment='').geturl(),
                 'run': r.headers.get('x-ms-workflow-run-id', '')}
        return data, trace
    except (requests.RequestException, ValueError):
        raise Problem(502, f'{key.upper()} did not respond correctly. Refresh before retrying.') from None


def catalogue(is_teacher=False):
    data, trace = call('raa')
    if not isinstance(data.get('value'), list):
        raise Problem(502, 'Invalid catalogue response.')
    return [s for s in data['value'] if is_teacher or s.get('status') == 'READY'], trace


def public_fields(row, is_teacher):
    # No storage paths, connector metadata, or private evidence in the public catalogue.
    fields = ('id owner_id title composer instrument genre difficulty key_signature license_type description '
              'score_access score_file_name score_bytes score_sha256 video_license video_access '
              'video_file_name video_bytes video_sha256 status created_at updated_at').split()
    if is_teacher:
        fields += ['score_evidence', 'video_evidence']
    data = {k: row.get(k) for k in fields}
    for kind in ('score', 'video'):
        data[kind + '_verified'] = bool(row.get(kind + '_sha256') and row.get(kind + '_bytes')
                                        and row.get(kind + '_blob_path'))
    return data


def endpoint(handler):
    def run(req):
        try:
            return handler(req)
        except Problem as err:
            return response({'error': str(err)}, err.status)
        except Exception as exc:
            # Never log bearer tokens, upstream URLs or request bodies.
            import logging
            logging.error("ScoreVault internal error (%s)", type(exc).__name__)
            return response({'error': 'Service unavailable. Check the function logs.'}, 503)
    return run
