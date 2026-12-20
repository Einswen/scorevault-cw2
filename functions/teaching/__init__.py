from datetime import datetime, timedelta, timezone

import azure.functions as func
from azure.storage.blob import BlobClient, BlobSasPermissions, generate_blob_sas

from shared import accounts, classroom
from shared.api import Problem, body, call, endpoint, response, score_id
from shared.media import attachment

TYPES = {'mp4': 'video/mp4'}


def all_records():
    return classroom.records(classroom.lists())


def user_map(rows):
    return {r['id']: r for r in rows if r.get('kind') == 'user'}


def actor_or_401(req):
    return accounts.require_actor(req)


def enrich(records, users):
    for r in records:
        if r.get('kind') == 'binding':
            r['student_name'] = (users.get(r['owner_id']) or {}).get('name', 'Student')
            r['teacher_name'] = (users.get(r['ref_id']) or {}).get('name', 'Teacher')
        elif r.get('kind') == 'assignment':
            r['teacher_name'] = (users.get(r.get('teacher_id')) or {}).get('name',
                                                                         (users.get(r['owner_id']) or {}).get('name', 'Teacher'))
            r['student_name'] = (users.get(r.get('student_id')) or {}).get('name', 'Student')
        elif r.get('kind') == 'submission':
            r['student_name'] = (users.get(r.get('student_id')) or {}).get('name', 'Student')
            r['teacher_name'] = (users.get(r.get('teacher_id')) or {}).get('name', 'Teacher')
    return records


def notification(user_id, text, category, ref_id):
    classroom.create('notification', owner_id=user_id, ref_id=ref_id, status='unread',
                     payload={'text': text, 'category': category, 'read': False})


def handle(req):
    who = actor_or_401(req)
    uid, role = who.get('id'), who.get('role')
    rows = all_records()
    users = user_map(rows)
    kind = req.route_params.get('kind')
    ident = req.route_params.get('id')

    if req.method == 'GET':
        if kind == 'users':
            return response({'value': [{'id': u['id'], 'name': u.get('name'), 'role': u.get('role'),
                                        **({'email': u.get('email')} if role == 'admin' else {})}
                                       for u in users.values()]})
        if kind == 'bindings':
            data = [r for r in rows if r.get('kind') == 'binding' and
                    (role == 'admin' or r.get('owner_id') == uid or r.get('ref_id') == uid)]
            return response({'value': enrich(data, users)})
        if kind == 'assignments':
            data = [r for r in rows if r.get('kind') == 'assignment' and
                    (role == 'admin' or (role == 'teacher' and r.get('owner_id') == uid) or
                     r.get('student_id') == uid)]
            return response({'value': enrich(data, users)})
        if kind == 'submissions':
            data = [r for r in rows if r.get('kind') == 'submission' and
                    (role == 'admin' or r.get('owner_id') == uid or r.get('teacher_id') == uid)]
            return response({'value': enrich(data, users)})
        if kind == 'notifications':
            data = [r for r in rows if r.get('kind') == 'notification' and r.get('owner_id') == uid]
            data.sort(key=lambda r: r.get('id') or 0, reverse=True)
            return response({'value': data})
        if kind == 'submission-video' and ident:
            row = classroom.get(int(ident))
            record = classroom.record(row)
            if record.get('kind') != 'submission':
                raise Problem(404, 'Recording not found.')
            if not (role == 'admin' or record.get('owner_id') == uid or record.get('teacher_id') == uid):
                raise Problem(403, 'Only the student or their teacher can open this recording.')
            name = row.get('file_name')
            blob_path = row.get('blob_path') or ''
            if not name or not blob_path.startswith('library/') or not row.get('file_sha256'):
                raise Problem(404, 'Recording is unavailable.')
            path = blob_path[len('library/'):]
            blob = BlobClient.from_connection_string(__import__('os').environ['AzureWebJobsStorage'], 'library', path,
                                                     retry_total=1, connection_timeout=5, read_timeout=10)
            if blob.get_blob_properties().size != row.get('file_bytes'):
                raise Problem(409, 'Recording size does not match the catalogue.')
            expires = datetime.now(timezone.utc) + timedelta(minutes=2)
            token = generate_blob_sas(account_name=blob.account_name, container_name='library', blob_name=path,
                                      account_key=blob.credential.account_key, permission=BlobSasPermissions(read=True),
                                      protocol='https', expiry=expires, content_type=TYPES.get(name.rsplit('.', 1)[-1].lower(), 'application/octet-stream'),
                                      content_disposition='inline')
            return response({'url': blob.url + '?' + token, 'expires': expires.isoformat(), 'name': name,
                             'bytes': row.get('file_bytes')})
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
            if any(r.get('kind') == 'binding' and r.get('owner_id') == uid and r.get('ref_id') == teacher['id']
                   for r in rows):
                raise Problem(409, 'You already have a link with this teacher.')
            result = classroom.create('binding', owner_id=uid, ref_id=teacher['id'], status='pending', payload={
                'student_name': who.get('name'), 'teacher_name': teacher.get('name'),
                'created': datetime.now(timezone.utc).isoformat()})
            if teacher.get('id'):
                notification(teacher['id'], f"{who.get('name')} asked to join your studio.", 'binding', int(result['id']))
            return response({'id': int(result['id'])}, 201)

        if kind == 'assignments':
            if role not in ('teacher', 'admin'):
                raise Problem(403, 'Only a teacher can assign homework.')
            try:
                student_id = int(data.get('student_id'))
                score = score_id(data.get('score_id'))
            except (TypeError, ValueError):
                raise Problem(422, 'Choose a student and a score.') from None
            student = users.get(student_id)
            if not student or student.get('role') != 'student':
                raise Problem(422, 'Choose a student account.')
            if role == 'teacher' and not any(r.get('kind') == 'binding' and r.get('status') == 'active'
                                             and r.get('owner_id') == student_id and r.get('ref_id') == uid for r in rows):
                raise Problem(403, 'That student is not linked to you.')
            annotation = str(data.get('annotation') or '').strip()
            if not annotation or len(annotation) > 2000:
                raise Problem(422, 'Write an annotation (1-2000 characters).')
            try:
                score_row, _ = call('ria', score)
            except Problem:
                raise Problem(404, 'Score not found.')
            if score_row.get('status') != 'READY':
                raise Problem(409, 'Choose a published score.')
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
            if any(r.get('kind') == 'submission' and r.get('ref_id') == assignment_id for r in rows):
                raise Problem(409, 'You already submitted this assignment.')
            meta = attachment(data, 'video')
            note = str(data.get('note') or '').strip()
            if len(note) > 1000:
                raise Problem(422, 'Keep the note under 1000 characters.')
            payload = {'assignment_id': assignment_id, 'teacher_id': assignment.get('teacher_id'),
                       'student_id': uid, 'student_name': who.get('name'),
                       'score_id': assignment.get('ref_id'), 'score_title': assignment.get('score_title'),
                       'note': note, 'submitted_at': datetime.now(timezone.utc).isoformat()}
            result = classroom.upload('submission', owner_id=uid, ref_id=assignment_id, status='submitted',
                                      payload=payload, **meta)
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
            if role not in ('teacher', 'admin') or (role != 'admin' and record.get('ref_id') != uid):
                raise Problem(403, 'Only the teacher can answer a request.')
            status = data.get('status')
            if status not in ('active', 'declined'):
                raise Problem(422, 'Choose accept or decline.')
            classroom.update(ident, status=status)
            if status == 'active':
                notification(record.get('owner_id'), f"{who.get('name')} accepted your request.", 'binding', ident)
            return response({'id': ident, 'status': status})

        if record.get('kind') == 'assignment' and kind == 'assignments':
            if role != 'admin' and (role != 'teacher' or record.get('owner_id') != uid):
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
            if role != 'admin' and record.get('teacher_id') != uid:
                raise Problem(403, 'Only the teacher can give feedback.')
            feedback = str(data.get('feedback') or '').strip()
            if len(feedback) > 2000:
                raise Problem(422, 'Keep the feedback under 2000 characters.')
            record['feedback'] = feedback
            record['reviewed_at'] = datetime.now(timezone.utc).isoformat()
            classroom.update(ident, payload=record, status='reviewed')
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
            if role != 'admin' and uid not in (record.get('owner_id'), record.get('ref_id')):
                raise Problem(403, 'Only the linked accounts can remove this link.')
        elif kind == 'assignments' and record.get('kind') == 'assignment':
            if role != 'admin' and (role != 'teacher' or record.get('owner_id') != uid):
                raise Problem(403, 'Only the teacher who set it can remove it.')
        elif kind == 'notifications' and record.get('kind') == 'notification':
            if record.get('owner_id') != uid:
                raise Problem(403, 'This notification belongs to someone else.')
        else:
            raise Problem(404, 'Unknown classroom resource.')
        classroom.delete(ident)
        return response(status=204)

    raise Problem(405, 'Method not supported on this resource.')


def main(req: func.HttpRequest) -> func.HttpResponse:
    return endpoint(handle)(req)
