import azure.functions as func

from shared.api import Problem, body, call, catalogue, endpoint, public_fields, response, score_id, teacher
from shared.media import attachment, issue, metadata, rights, verify_files


def handle(req):
    editor = teacher(req)
    if req.method != 'GET' and not editor:
        raise Problem(401, 'Teacher access is required to make changes.')
    raw_id = req.route_params.get('id')
    kind = req.route_params.get('asset')
    if raw_id is None:
        if req.method == 'GET':
            items, trace = catalogue(editor)
            return response({'value': [public_fields(s, editor) for s in items],
                             'teacher': editor, 'trace': trace})
        if req.method == 'POST':
            obj = body(req)
            result, trace = call('cia', payload={**metadata(obj), **attachment(obj, 'score')})
            return response({'id': score_id(result['id']), 'trace': trace}, 201)
    else:
        ident = score_id(raw_id)
        if kind == 'check' and req.method == 'GET':
            if not editor:
                raise Problem(403, 'Only the teacher can check stored files.')
            row, trace = call('ria', ident)
            return response({**verify_files(row), 'trace': trace})
        if kind and kind not in ('score', 'video'):
            raise Problem(404, 'Unknown file type.')
        if req.method == 'GET':
            row, trace = call('ria', ident)
            if not editor and row.get('status') != 'READY':
                raise Problem(404, 'Score not found.')
            data = issue(row, kind, editor) if kind else public_fields(row, editor)
            return response({**data, 'trace': trace})
        if req.method == 'POST' and kind == 'video':
            obj = body(req)
            result, trace = call('vup', ident, {**rights(obj, 'video'), **attachment(obj, 'video')})
            return response({'id': result['id'], 'trace': trace})
        if req.method == 'PUT' and not kind:
            row, _ = call('ria', ident)
            result, trace = call('uia', ident, metadata(body(req), row))
            return response({'id': result['id'], 'trace': trace})
        if req.method == 'DELETE' and not kind:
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
