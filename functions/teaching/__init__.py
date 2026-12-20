from datetime import datetime, timedelta, timezone

import azure.functions as func
from azure.storage.blob import BlobClient, BlobSasPermissions, generate_blob_sas

from shared import accounts, classroom
from shared.access import participant, public
from shared.api import Problem, body, call, endpoint, response, score_id
from shared.media import attachment

TYPES = {'mp4': 'video/mp4', 'webm': 'video/webm'}


def all_records(kind):
    return classroom.records(classroom.lists(kind))


def user_map(rows):
    return {r['id']: r for r in rows if r.get('kind') == 'user'}


def actor_or_401(req):
    return accounts.require_actor(req)


def notification(user_id, text, category, ref_id):
    classroom.create('notification', owner_id=user_id, ref_id=ref_id, status='unread',
                     payload={'text': text, 'category': category, 'read': False})


def handle(req, review):
    who = actor_or_401(req)
    uid, role = who.get('id'), who.get('role')
    kind = req.route_params.get('kind')
    ident = req.route_params.get('id')
    if uid is None or (role == 'admin' and kind not in ('users', 'notifications')):
        raise Problem(403, 'Teaching records are private to the student and teacher.')
    if kind == 'users' and role != 'admin':
        raise Problem(403, 'Only administrators can view the directory.')
    directory = kind == 'users' or (req.method == 'POST' and kind in ('assignments', 'bindings'))
    users = user_map(all_records('user')) if directory else {}
    rows = []
    if req.method == 'GET' and kind in ('bindings','assignments','submissions','notifications'):
        rows = all_records(kind[:-1])
    elif req.method == 'POST' and kind in ('assignments','bindings','submissions'):
        rows = all_records('submission' if kind == 'submissions' else 'binding')

    if req.method == 'GET':
        if kind == 'users':
            return response({'value': [{'id': u['id'], 'name': u.get('name'), 'role': u.get('role'),
                                        **({'email': u.get('email')} if role == 'admin' else {})}
                                       for u in users.values()]})
        if kind == 'bindings':
            data = [r for r in rows if r.get('kind') == 'binding' and
                    (r.get('owner_id') == uid or r.get('ref_id') == uid)]
            return response({'value': data})
        if kind == 'assignments':
            data = [r for r in rows if r.get('kind') == 'assignment' and
                    participant(r, who)]
            return response({'value': data})
        if kind == 'submissions':
            data = [r for r in rows if r.get('kind') == 'submission' and
                    r.get('status') in ('submitted', 'reviewed') and r.get('has_file') and participant(r, who)]
            return response({'value': data})
        if kind == 'notifications':
            data = [r for r in rows if r.get('kind') == 'notification' and r.get('owner_id') == uid]
            data.sort(key=lambda r: r.get('id') or 0, reverse=True)
            return response({'value': data})
        if kind == 'submission-video' and ident:
            row = classroom.get(int(ident))
            record = classroom.record(row)
            if record.get('kind') != 'submission':
                raise Problem(404, 'Recording not found.')
            if not participant(record, who):
                raise Problem(403, 'Only the student or their teacher can open this recording.')
            name = row.get('file_name')
            blob_path = row.get('blob_path') or ''
            if not name or blob_path not in (f'library/submissions/{int(ident)}/video/{name}',
                                         f'library/{int(ident)}/video/{name}') or not row.get('file_sha256'):
                raise Problem(404, 'Recording is unavailable.')
            path = blob_path[len('library/'):]
            blob = BlobClient.from_connection_string(__import__('os').environ['AzureWebJobsStorage'], 'library', path,
                                                     retry_total=1, connection_timeout=5, read_timeout=10)
            props = blob.get_blob_properties()
            meta = props.metadata or {}
            if meta.get('sv_review') == 'mismatch' or (meta.get('sv_sha256') and
                                                      meta['sv_sha256'] != row.get('file_sha256')):
                raise Problem(409, 'This recording failed its file check.')
            if props.size != row.get('file_bytes'):
                raise Problem(409, 'Recording size does not match the catalogue.')
            expires = datetime.now(timezone.utc) + timedelta(minutes=2)
            token = generate_blob_sas(account_name=blob.account_name, container_name='library', blob_name=path,
                                      account_key=blob.credential.account_key, permission=BlobSasPermissions(read=True),
                                      protocol='https', expiry=expires, content_type=TYPES.get(name.rsplit('.', 1)[-1].lower(), 'application/octet-stream'),
                                      content_disposition='inline')
            return response({'url': blob.url + '?' + token, 'expires': expires.isoformat(), 'name': name,
                             'bytes': row.get('file_bytes'), 'review': meta.get('sv_review','pending'),
                             'duration_seconds': meta.get('sv_seconds'), 'checked_at': meta.get('sv_checked')})
        raise Problem(404, 'Unknown classroom resource.')

    if req.method == 'POST':
        data = body(req)
        if kind == 'bindings':
            if role != 'student':
                raise Problem(403, 'Only a student can ask to join a teacher.')
            teacher = next((u for u in users.values()
                            if (u.get('email') or '').lower() == str(data.get('teacher_email') or '').strip().lower()), None)
            if not teacher or teacher.get('role') != 'teacher':
                raise Problem(422, 'No teacher uses that email.')
            if any(r.get('kind') == 'binding' and r.get('owner_id') == uid and r.get('ref_id') == teacher['id'] and r.get('status') != 'declined'
                   for r in rows):
                raise Problem(409, 'You already have a link with this teacher.')
            result = classroom.create('binding', owner_id=uid, ref_id=teacher['id'], status='pending', payload={
                'student_name': who.get('name'), 'teacher_name': teacher.get('name'),
                'created': datetime.now(timezone.utc).isoformat()})
            if teacher.get('id'):
                notification(teacher['id'], f"{who.get('name')} asked to join your studio.", 'binding', int(result['id']))
            return response({'id': int(result['id'])}, 201)

        if kind == 'assignments':
            if role != 'teacher':
                raise Problem(403, 'Only a teacher can assign homework.')
            try:
                student_id = int(data.get('student_id'))
                score = score_id(data.get('score_id'))
            except (TypeError, ValueError):
                raise Problem(422, 'Choose a student and a score.') from None
            student = users.get(student_id)
            if not student or student.get('role') != 'student':
                raise Problem(422, 'Choose a student account.')
            if not any(r.get('kind') == 'binding' and r.get('status') == 'active'
                                             and r.get('owner_id') == student_id and r.get('ref_id') == uid for r in rows):
                raise Problem(403, 'That student is not linked to you.')
            annotation = str(data.get('annotation') or '').strip()
            if not annotation or len(annotation) > 2000:
                raise Problem(422, 'Write an annotation (1-2000 characters).')
            try:
                score_row, _ = call('ria', score)
            except Problem:
                raise Problem(404, 'Score not found.')
            if not public(score_row):
                raise Problem(409, 'Only public scores can be assigned.')
            payload = {'student_id': student_id, 'student_name': student.get('name'),
                       'teacher_id': uid, 'teacher_name': who.get('name'), 'annotation': annotation,
                       'due_at': str(data.get('due_at') or '')[:40], 'score_title': score_row.get('title'),
                       'score_composer': score_row.get('composer'),
                       'created': datetime.now(timezone.utc).isoformat()}
            result = classroom.create('assignment', owner_id=uid, ref_id=score, status='open', payload=payload)
            notification(student_id, f"{who.get('name')} assigned you “{score_row.get('title')}”.", 'assignment',
                         int(result['id']))
            return response({'id': int(result['id'])}, 201)

        if kind == 'submissions':
            if role != 'student':
                raise Problem(403, 'Only a student can upload a performance.')
            try:
                assignment_id = int(data.get('assignment_id'))
            except (TypeError, ValueError):
                raise Problem(422, 'Choose an assignment.') from None
            assignment_row = classroom.get(assignment_id)
            assignment = classroom.record(assignment_row)
            if assignment.get('kind') != 'assignment' or assignment.get('student_id') != uid:
                raise Problem(404, 'Assignment not found.')
            if any(r.get('kind') == 'submission' and r.get('ref_id') == assignment_id
                   and r.get('has_file') for r in rows):
                raise Problem(409, 'You already submitted this assignment.')
            meta = attachment(data, 'video')
            note = str(data.get('note') or '').strip()
            if len(note) > 1000:
                raise Problem(422, 'Keep the note under 1000 characters.')
            payload = {'assignment_id': assignment_id, 'teacher_id': assignment.get('teacher_id'),
                       'student_id': uid, 'student_name': who.get('name'),
                       'score_id': assignment.get('ref_id'), 'score_title': assignment.get('score_title'),
                       'note': note, 'submitted_at': datetime.now(timezone.utc).isoformat()}
            result = classroom.upload('submission', owner_id=uid, ref_id=assignment_id, status='uploading',
                                      payload=payload, **meta)
            review.set(str(int(result['id'])))
            classroom.update(assignment_id, status='submitted')
            if assignment.get('teacher_id'):
                notification(assignment['teacher_id'],
                             f"{who.get('name')} submitted “{assignment.get('score_title')}”.",
                             'submission', int(result['id']))
            return response({'id': int(result['id'])}, 201)

        raise Problem(404, 'Unknown classroom resource.')

    if req.method == 'PUT' and ident:
        ident = int(ident)
        row = classroom.get(ident)
        record = classroom.record(row)
        data = body(req)

        if record.get('kind') == 'binding' and kind == 'bindings':
            if role != 'teacher' or record.get('ref_id') != uid:
                raise Problem(403, 'Only the teacher can answer a request.')
            status = data.get('status')
            if status not in ('active', 'declined'):
                raise Problem(422, 'Choose accept or decline.')
            classroom.update(ident, status=status)
            if status == 'active' and record.get('status') != 'active':
                notification(record.get('owner_id'), f"{who.get('name')} accepted your request.", 'binding', ident)
            return response({'id': ident, 'status': status})

        if record.get('kind') == 'assignment' and kind == 'assignments':
            if role != 'teacher' or record.get('owner_id') != uid:
                raise Problem(403, 'Only the teacher who set it can change it.')
            if 'annotation' in data:
                annotation = str(data.get('annotation') or '').strip()
                if not annotation or len(annotation) > 2000:
                    raise Problem(422, 'Write an annotation (1-2000 characters).')
                record['annotation'] = annotation
            if 'due_at' in data:
                record['due_at'] = str(data.get('due_at') or '')[:40]
            classroom.update(ident, payload=record)
            return response({'id': ident})

        if record.get('kind') == 'submission' and kind == 'submissions':
            if role != 'teacher' or not participant(record, who) or not record.get('has_file'):
                raise Problem(403, 'Only the teacher can give feedback.')
            feedback = str(data.get('feedback') or '').strip()
            if not feedback or len(feedback) > 2000:
                raise Problem(422, 'Keep the feedback under 2000 characters.')
            record['feedback'] = feedback
            record['reviewed_at'] = datetime.now(timezone.utc).isoformat()
            classroom.update(ident, payload=record, status='reviewed')
            classroom.update(record['ref_id'], status='reviewed')
            if record.get('owner_id'):
                notification(record['owner_id'], f"Your teacher reviewed “{record.get('score_title')}”.", 'feedback', ident)
            return response({'id': ident})

        if record.get('kind') == 'notification' and kind == 'notifications':
            if record.get('owner_id') != uid:
                raise Problem(403, 'This notification belongs to someone else.')
            record['read'] = True
            classroom.update(ident, payload=record, status='read')
            return response({'id': ident})

        raise Problem(404, 'Unknown classroom resource.')

    if req.method == 'DELETE' and ident:
        ident = int(ident)
        row = classroom.get(ident)
        record = classroom.record(row)
        if kind == 'bindings' and record.get('kind') == 'binding':
            if uid not in (record.get('owner_id'), record.get('ref_id')):
                raise Problem(403, 'Only the linked accounts can remove this link.')
        elif kind == 'assignments' and record.get('kind') == 'assignment':
            if role != 'teacher' or record.get('owner_id') != uid:
                raise Problem(403, 'Only the teacher who set it can remove it.')
        elif kind == 'notifications' and record.get('kind') == 'notification':
            if record.get('owner_id') != uid:
                raise Problem(403, 'This notification belongs to someone else.')
        else:
            raise Problem(404, 'Unknown classroom resource.')
        classroom.delete(ident)
        return response(status=204)

    raise Problem(405, 'Method not supported on this resource.')


def main(req: func.HttpRequest, review: func.Out[str]) -> func.HttpResponse:
    return endpoint(lambda request: handle(request, review))(req)
