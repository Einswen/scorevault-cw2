"""Teaching-layer records stored in dbo.classroom through the classroom Logic Apps."""
import json
import re
from urllib.parse import urlsplit

import requests

from .api import Problem


def _url(env_name, ident=None):
    template = __import__('os').environ.get(env_name, '')
    if not template:
        raise Problem(503, 'Workflow is unavailable.')
    if ident is not None:
        template = re.sub(r'\{id\}|%7Bid%7D', str(ident), template, flags=re.I)
    parts = urlsplit(template)
    if parts.scheme != 'https' or not (parts.hostname or '').endswith('.logic.azure.com'):
        raise Problem(503, 'Workflow is unavailable.')
    return template


def call(env_name, method, ident=None, payload=None, expected=(200, 201, 204), params=None):
    url = _url(env_name, ident)
    try:
        response = requests.request(method, url, params=params, json=payload, timeout=(8, 70), allow_redirects=False)
    except requests.RequestException:
        raise Problem(502, 'Classroom service did not respond. Refresh and try again.') from None
    if response.status_code == 404:
        raise Problem(404, 'Record not found.')
    if response.status_code in (400, 409, 422):
        raise Problem(response.status_code, 'Request was rejected.')
    if response.status_code not in expected:
        raise Problem(502, 'Classroom service did not complete. Check run history and retry.')
    if response.status_code == 204 or not response.content:
        return {}
    try:
        data = response.json()
    except ValueError:
        raise Problem(502, 'Unexpected workflow result.') from None
    if not isinstance(data, dict):
        raise Problem(502, 'Unexpected workflow result.')
    return data


def lists(kind=None):
    if kind not in (None, 'user', 'binding', 'assignment', 'submission', 'notification'):
        raise ValueError('Unknown record type')
    data = call('CLASSROOM_RAA_URL', 'GET', expected=(200,), params={'kind':kind} if kind else None)
    if not isinstance(data.get('value'), list):
        raise Problem(502, 'Invalid classroom listing.')
    return [row for row in data['value'] if kind is None or row.get('kind') == kind]


def get(ident):
    return call('CLASSROOM_RIA_URL', 'GET', ident, expected=(200,))


def create(kind, owner_id=None, ref_id=None, status=None, payload=None):
    return call('CLASSROOM_CIA_URL', 'POST', payload={
        'kind': kind, 'owner_id': owner_id, 'ref_id': ref_id, 'status': status,
        'payload': json.dumps(payload or {}, ensure_ascii=False)})


def update(ident, **fields):
    row = get(ident)
    merged = {k: row.get(k) for k in ('kind', 'owner_id', 'ref_id', 'status', 'payload')}
    merged.update(fields)
    if isinstance(merged.get('payload'), dict):
        merged['payload'] = json.dumps(merged['payload'], ensure_ascii=False)
    return call('CLASSROOM_UIA_URL', 'PUT', ident, merged)


def delete(ident):
    return call('CLASSROOM_DIA_URL', 'DELETE', ident, expected=(204,))


def upload(kind, owner_id, ref_id, status, payload, file_name, file_content, file_sha256, file_bytes):
    return call('CLASSROOM_UPLOAD_URL', 'POST', payload={
        'kind': kind, 'owner_id': owner_id, 'ref_id': ref_id, 'status': status,
        'payload': json.dumps(payload or {}, ensure_ascii=False), 'file_name': file_name,
        'file_content': file_content, 'file_sha256': file_sha256, 'file_bytes': file_bytes})


def record(row):
    try:
        payload = json.loads(row.get('payload') or '{}')
    except (TypeError, json.JSONDecodeError):
        payload = {}
    if not isinstance(payload, dict):
        payload = {}
    data = {**payload, 'id': row.get('id'), 'kind': row.get('kind'), 'owner_id': row.get('owner_id'),
            'ref_id': row.get('ref_id'), 'status': row.get('status'),
            'created_at': row.get('created_at'), 'updated_at': row.get('updated_at')}
    if row.get('file_name'):
        data['file_name'] = row['file_name']
        data['has_file'] = bool(row.get('blob_path') and row.get('file_sha256'))
    return data


def records(rows):
    return [record(r) for r in rows]
