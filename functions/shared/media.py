import base64
import binascii
import hashlib
import logging
import os
from datetime import datetime, timedelta, timezone
from pathlib import PurePath

from azure.core.exceptions import ResourceNotFoundError
from azure.storage.blob import BlobClient, BlobSasPermissions, generate_blob_sas

from .api import Problem

TYPES = {'.pdf': 'application/pdf', '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg',
         '.mid': 'audio/midi', '.midi': 'audio/midi', '.musicxml': 'application/vnd.recordare.musicxml+xml',
         '.xml': 'application/xml', '.mp4': 'video/mp4', '.webm': 'video/webm'}


def text(obj, key, limit, required=False):
    value = obj.get(key)
    if value is None:
        value = ''
    if not isinstance(value, str) or len(value.strip().encode('utf-16-le')) > 2 * limit:
        raise Problem(400, f'Invalid {key} (maximum {limit} characters).')
    value = value.strip()
    if required and not value:
        raise Problem(400, f'{key.replace("_"," ").capitalize()} is required.')
    return value or None


def rights(obj, kind, required=True):
    licence = 'license_type' if kind == 'score' else 'video_license'
    access, evidence = kind + '_access', kind + '_evidence'
    basis, visibility = obj.get(licence), obj.get(access, 'PRIVATE')
    if basis not in ('ORIGINAL', 'PUBLIC_DOMAIN', 'LICENSED') or visibility not in ('PUBLIC', 'PRIVATE'):
        raise Problem(422, 'Choose a rights basis and an audience for each file.')
    ref = text(obj, evidence, 200)
    if not ref and (required or visibility == 'PUBLIC'):
        raise Problem(422, 'A rights reference is required before publishing.')
    return {licence: basis, access: visibility, evidence: ref}


def metadata(obj, current=None):
    result = {k: text(obj, k, n, k in ('title', 'composer', 'instrument'))
              for k, n in [('title', 200), ('composer', 200), ('genre', 100), ('instrument', 100),
                           ('key_signature', 20), ('description', 1000)]}
    difficulty = obj.get('difficulty')
    if difficulty is not None and (type(difficulty) is not int or not 1 <= difficulty <= 5):
        raise Problem(400, 'Difficulty must be 1 to 5.')
    result['difficulty'] = difficulty
    result.update(rights(obj, 'score', current is None or bool(current.get('score_file_name'))))
    if current is not None:
        if 'file_content' in obj or 'file_name' in obj:
            raise Problem(400, 'PUT updates metadata only.')
        if current.get('video_file_name'):
            result.update(rights({**current, **obj}, 'video'))
            if result['score_access'] == 'PRIVATE':
                result['video_access'] = 'PRIVATE'
        else:
            result.update(video_license=None, video_access='PRIVATE', video_evidence=None)
    return result


def attachment(obj, kind):
    name = text(obj, 'file_name', 150, True)
    ext = PurePath(name).suffix.lower()
    if name.startswith('.') or any(ord(c) < 32 or c in '/\\?#%":*<>|' for c in name):
        raise Problem(400, 'Use a simple file name without paths or special characters.')
    if ext not in TYPES or (kind == 'video') != (ext in ('.mp4', '.webm')):
        raise Problem(415, 'Unsupported file format.')
    content = obj.get('file_content')
    limit = (12 if kind == 'video' else 6) * 1024 * 1024
    if not isinstance(content, str) or not content:
        raise Problem(400, 'File content is required.')
    if len(content) > 4 * ((limit + 2) // 3):
        raise Problem(413, 'File is too large.')
    try:
        raw = base64.b64decode(content, validate=True)
    except (ValueError, binascii.Error):
        raise Problem(400, 'File encoding is invalid.') from None
    if len(raw) > limit:
        raise Problem(413, 'File is too large.')
    valid = ((ext == '.pdf' and raw.startswith(b'%PDF-') and b'%%EOF' in raw[-1024:])
             or (ext == '.mp4' and raw[4:8] == b'ftyp' and b'moov' in raw and b'mdat' in raw)
             or (ext == '.webm' and raw[:4] == b'\x1aE\xdf\xa3' and b'webm' in raw[:64])
             or (ext == '.png' and raw.startswith(b'\x89PNG\r\n\x1a\n') and b'IEND' in raw[-16:])
             or (ext in ('.jpeg', '.jpg') and raw.startswith(b'\xff\xd8\xff') and raw.endswith(b'\xff\xd9'))
             or (ext in ('.mid', '.midi') and raw.startswith(b'MThd') and b'MTrk' in raw)
             or (ext in ('.xml', '.musicxml') and b'<score-' in raw[:4096]))
    if not valid:
        raise Problem(415, 'File content does not match its extension.')
    return {'file_name': name, 'file_content': content, 'file_bytes': len(raw),
            'file_sha256': hashlib.sha256(raw).hexdigest()}


def asset(row, kind, is_owner):
    ident = int(row['id'])
    name = row.get(kind + '_file_name')
    if not name or row.get('status') != 'READY':
        raise Problem(404, 'File is not available.')
    if not is_owner and row.get(kind + '_access') != 'PUBLIC':
        logging.info("ACCESS_DENIED id=%s asset=%s", ident, kind)
        raise Problem(403, 'Only the uploader can open this file.')
    path = f'{ident}/{kind}/{name}'
    if (row.get(kind + '_blob_path') != 'library/' + path or not row.get(kind + '_evidence')
            or not row.get(kind + '_sha256') or not row.get(kind + '_bytes')
            or row.get('license_type' if kind == 'score' else 'video_license') not in ('ORIGINAL','LICENSED','PUBLIC_DOMAIN')):
        raise Problem(409, 'This legacy file has no verified upload. Use a new edition.')
    blob = BlobClient.from_connection_string(os.environ['AzureWebJobsStorage'], 'library', path,
                                             retry_total=1, connection_timeout=5, read_timeout=10)
    return blob, path, name


def verify_files(row):
    """Compare the published SQL manifest with private Blob bytes, on demand."""
    results = []
    for kind, mib in [('score', 6), ('video', 12)]:
        if not row.get(kind + '_file_name'):
            continue
        blob, path, _ = asset(row, kind, True)
        expected = row[kind + '_bytes']
        if type(expected) is not int or not 0 < expected <= mib * 1024 * 1024:
            raise Problem(409, 'File size outside the verification limit.')
        item = {'kind': kind, 'path': 'library/' + path, 'audience': row.get(kind + '_access'),
                'expected_bytes': expected, 'expected_sha256': row[kind + '_sha256']}
        try:
            # A bounded extra byte detects appended data without reading an arbitrary object.
            stream = blob.download_blob(offset=0, length=expected + 1)
            digest = hashlib.sha256()
            count = 0
            for block in stream.chunks():
                digest.update(block)
                count += len(block)
            item.update(bytes_read=count, actual_sha256=digest.hexdigest(),
                        result='match' if count == expected and digest.hexdigest() == item['expected_sha256']
                        else 'mismatch')
        except ResourceNotFoundError:
            item.update(result='missing')
        results.append(item)
    if not results:
        raise Problem(409, 'No uploaded files to check.')
    return {'id': int(row['id']), 'files': results, 'checked_at': datetime.now(timezone.utc).isoformat()}


def issue(row, kind, is_owner):
    blob, path, name = asset(row, kind, is_owner)
    ident = int(row['id'])
    if blob.get_blob_properties().size != row[kind + '_bytes']:
        raise Problem(409, 'File length does not match the catalogue.')
    expires = datetime.now(timezone.utc) + timedelta(minutes=2)
    ext = PurePath(name).suffix.lower()
    token = generate_blob_sas(account_name=blob.account_name, container_name='library', blob_name=path,
                              account_key=blob.credential.account_key, permission=BlobSasPermissions(read=True),
                              protocol='https', expiry=expires, content_type=TYPES[ext],
                              content_disposition='inline' if ext in ('.pdf','.mp4','.webm','.png','.jpg','.jpeg') else 'attachment')
    logging.info("SAS_ISSUED id=%s asset=%s viewer=%s", ident, kind, 'owner' if is_owner else 'reader')
    return {'url': blob.url + '?' + token, 'expires': expires.isoformat(), 'bytes': row[kind + '_bytes']}
