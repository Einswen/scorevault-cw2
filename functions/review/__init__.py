"""Inspect published performances asynchronously without exposing signed links."""
import hashlib
import logging
import os
import struct
from datetime import datetime, timezone
from pathlib import PurePosixPath

import azure.functions as func
from azure.core import MatchConditions
from azure.storage.blob import BlobClient

from shared import classroom
from shared.api import Problem, score_id


def boxes(raw, start, end):
    while start + 8 <= end:
        n, kind = struct.unpack_from('>I4s', raw, start)
        header = 8
        if n == 1:
            if start + 16 > end:
                return
            n, header = struct.unpack_from('>Q',raw,start+8)[0], 16
        if n == 0:
            n = end - start
        if n < header or start + n > end:
            return
        yield kind, start + header, start + n
        start += n


def duration(raw):
    """MP4 movie-header time in seconds. Other formats still get byte verification."""
    for kind, start, end in boxes(raw, 0, len(raw)):
        if kind != b'moov':
            continue
        for tag, pos, limit in boxes(raw,start,end):
            if tag != b'mvhd' or pos >= limit or raw[pos] not in (0,1):
                continue
            long_time = raw[pos] == 1
            offset, fmt = (20, '>IQ') if long_time else (12, '>II')
            if pos + offset + struct.calcsize(fmt) <= limit:
                scale, ticks = struct.unpack_from(fmt, raw, pos+offset)
                if scale and 0 < ticks < (2**(64 if long_time else 32)-1):
                    return round(ticks/scale,1)
    return None


def main(job: func.QueueMessage):
    ident = score_id(job.get_body().decode('ascii'))
    try:
        row = classroom.get(ident)
    except Problem as exc:
        if exc.status == 404:
            return
        raise
    name = row.get('file_name') or ''
    path = row.get('blob_path') or ''
    if (row.get('kind') != 'submission' or row.get('status') not in ('submitted','reviewed')
            or not name or PurePosixPath(name).name != name
            or path not in (f'library/{ident}/video/{name}', f'library/submissions/{ident}/video/{name}')
            or not 0 < (row.get('file_bytes') or 0) <= 12*1024*1024):
        return
    blob = BlobClient.from_connection_string(os.environ['AzureWebJobsStorage'],'library',path[8:])
    props = blob.get_blob_properties()
    meta = dict(props.metadata or {})
    if meta.get('sv_sha256') == row.get('file_sha256') and meta.get('sv_review') == 'verified':
        return
    raw = blob.download_blob(offset=0, length=row['file_bytes']+1).readall()
    digest = hashlib.sha256(raw).hexdigest()
    ok = len(raw) == row['file_bytes'] == props.size and digest == row.get('file_sha256')
    meta.update(sv_sha256=digest, sv_review='verified' if ok else 'mismatch',
                sv_checked=datetime.now(timezone.utc).isoformat())
    seconds = duration(raw) if ok and name.lower().endswith('.mp4') else None
    if seconds is not None:
        meta['sv_seconds'] = str(seconds)
    else:
        meta.pop('sv_seconds',None)
    blob.set_blob_metadata(meta, etag=props.etag, match_condition=MatchConditions.IfNotModified)
    logging.info('Performance %d %s', ident, meta['sv_review'])
