import azure.functions as func

from shared.accounts import actor
from shared.api import Problem, body, call, catalogue, endpoint, response, score_id
from shared.media import attachment, issue, metadata, rights, verify_files


from shared import classroom
from shared.access import owns, can_manage, can_see, present


def protect_assignments(ident):
    if any(r.get("kind") == "assignment" and r.get("ref_id") == ident for r in classroom.lists("assignment")):
        raise Problem(409, "This score is assigned. Remove the linked homework before deleting or hiding it.")


def handle(req):
    who = actor(req)
    editor = bool(who)
    raw_id = req.route_params.get('id')
    kind = req.route_params.get('asset')
    if req.method != 'GET' and not who:
        raise Problem(401, 'Sign in to upload or manage scores.')
    if raw_id is None:
        if req.method == 'GET':
            items, trace = catalogue(editor)
            visible = [s for s in items if can_see(s, who)]
            return response({'value': [present(s, who) for s in visible],
                             'signed_in': editor, 'trace': trace})
        if req.method == 'POST':
            obj = body(req)
            result, trace = call('cia', payload={**metadata(obj), **attachment(obj, 'score'),
                                                 'owner_id': (who or {}).get('id')})
            return response({'id': score_id(result['id']), 'trace': trace}, 201)
    else:
        ident = score_id(raw_id)
        if kind == 'check' and req.method == 'GET':
            if not who:
                raise Problem(403, 'Only the owner or an administrator can check stored files.')
            row, trace = call('ria', ident)
            if not owns(row, who):
                raise Problem(403, 'Only the owner can verify stored files.')
            return response({**verify_files(row), 'trace': trace})
        if kind and kind not in ('score', 'video'):
            raise Problem(404, 'Unknown file type.')
        if req.method == 'GET':
            row, trace = call('ria', ident)
            if not can_see(row, who):
                raise Problem(404, 'Score not found.')
            data = issue(row, kind, owns(row, who)) if kind else present(row, who)
            return response({**data, 'trace': trace})
        if req.method == 'POST' and kind == 'video':
            row, _ = call('ria', ident)
            if not owns(row, who):
                raise Problem(403, 'Only the owner can add a demonstration.')
            obj = body(req)
            if row.get('score_access') == 'PRIVATE':
                obj['video_access'] = 'PRIVATE'
            result, trace = call('vup', ident, {**rights(obj, 'video'), **attachment(obj, 'video')})
            return response({'id': result['id'], 'trace': trace})
        if req.method == 'PUT' and not kind:
            row, _ = call('ria', ident)
            if not can_manage(row, who):
                raise Problem(403, 'Only the owner or an administrator can edit this score.')
            obj = body(req)
            if not owns(row, who):
                if obj.get('score_access') != 'PUBLIC':
                    raise Problem(403, 'Only the owner can change visibility.')
                for key in ('video_license', 'video_access', 'video_evidence'):
                    obj.pop(key, None)
            if row.get('score_access') == 'PUBLIC' and obj.get('score_access') == 'PRIVATE':
                protect_assignments(ident)
            result, trace = call('uia', ident, metadata(obj, row))
            return response({'id': result['id'], 'trace': trace})
        if req.method == 'DELETE' and not kind:
            row, _ = call('ria', ident)
            if not can_manage(row, who):
                raise Problem(403, 'Only the owner or an administrator can delete this score.')
            protect_assignments(ident)
            _, trace = call('dia', ident)
            # A 204 carries no JSON body. Export only the query-free workflow path and run ID.
            reply = response(status=204)
            reply.headers['X-Workflow-Uri'] = trace['uri']
            reply.headers['X-Workflow-Run'] = trace['run']
            reply.headers['Access-Control-Expose-Headers'] = 'X-Workflow-Uri, X-Workflow-Run'
            return reply
    raise Problem(405, 'Method not supported on this resource.')


def main(req: func.HttpRequest) -> func.HttpResponse:
    return endpoint(handle)(req)
