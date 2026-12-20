"""Build portable Azure Logic Apps (Consumption) definitions. No credentials."""
import json
from pathlib import Path

DIR = Path(__file__).resolve().parents[1] / 'infra/workflows'
SCHEMA = 'https://schema.management.azure.com/providers/Microsoft.Logic/schemas/2016-06-01/workflowdefinition.json#'
TABLE = "/v2/datasets/default,default/tables/@{encodeURIComponent(encodeURIComponent('[dbo].[scores]'))}/items"
ID = "int(triggerOutputs()['relativePathParameters']['id'])"
NEW = "body('Insert_row')['id']"
ROW = TABLE + "/@{" + ID + "}"
CREATED = TABLE + "/@{" + NEW + "}"
FIRST = "first(body('Find_score')['value'])"
META = 'title composer instrument genre difficulty key_signature license_type description score_access score_evidence'
MEDIA = 'video_access video_license video_evidence'
FAIL = ['Failed', 'TimedOut']
DONE = ['Succeeded', *FAIL]


def after(name, states=None):
    return {name: states or ['Succeeded']} if name else {}


def reply(code, body=None, dependency=None, states=None):
    inputs = {'statusCode': code}
    if body is not None:
        inputs.update(body=body, headers={'Content-Type': 'application/json'})
    return {'type': 'Response', 'kind': 'Http', 'inputs': inputs, 'runAfter': after(dependency, states)}


def branch(condition, yes, no=None, dependency=None, states=None):
    result = {'type': 'If', 'expression': condition, 'actions': yes, 'runAfter': after(dependency, states)}
    if no:
        result['else'] = {'actions': no}
    return result


def connector(method, path, dependency=None, *, blob=False, **options):
    conn = 'scorevault-blob' if blob else 'scorevault-sql'
    host = {"connection": {"name": f"@parameters('$connections')['{conn}']['connectionId']"}}
    return {'type': 'ApiConnection', 'inputs': dict(host=host, method=method, path=path, **options),
            'runAfter': after(dependency)}


def fields(names):
    return {k: f"@triggerBody()?['{k}']" for k in names.split()}


def workflow(method, route, actions):
    trigger = {'method': method, 'relativePath': route, 'schema': {}}
    if method in ['POST', 'PUT']:
        trigger['schema'] = {'type': 'object'}
    return {'$schema': SCHEMA, 'contentVersion': '2.0.0.0',
            'parameters': {'$connections': {'type': 'Object', 'defaultValue': {}}},
            'triggers': {'library': {'type': 'Request', 'kind': 'Http', 'inputs': trigger}},
            'actions': actions}


def existing(actions):
    return {
        'Find_score': connector('get', TABLE, queries={'$filter': 'id eq @{' + ID + '}', '$top': 1}),
        'Found': branch({"equals": ["@empty(body('Find_score')['value'])", False]}, actions,
                        {'Not_found': reply(404, {'error': 'Score not found.'})}, 'Find_score'),
        'Lookup_failed': reply(502, {'error': 'SQL lookup failed.'}, 'Find_score', FAIL)
    }


def upload(kind):
    new = kind == 'score'
    key = NEW if new else ID
    name = "@{concat(string(" + key + "), '/" + kind + "/', triggerBody()['file_name'])}"
    dest = CREATED if new else ROW
    attrs = {kind + '_file_name': "@triggerBody()['file_name']", kind + '_blob_path': 'library/' + name,
             kind + '_bytes': "@triggerBody()['file_bytes']", kind + '_sha256': "@triggerBody()['file_sha256']",
             'updated_at': '@utcNow()'}
    if new:
        attrs['status'] = 'READY'
    else:
        attrs.update(fields(MEDIA))
    ops = {
        'Create_blob': connector('post', '/datasets/default/files', 'Insert_row' if new else None, blob=True,
                                 queries={'folderPath': 'library', 'name': name},
                                 body="@base64ToBinary(triggerBody()['file_content'])"),
        'Publish': connector('patch', dest, 'Create_blob', body=attrs),
        'Saved': reply(201 if new else 200, {'id': '@' + key, 'media': kind}, 'Publish'),
        'Publish_failed': reply(502, {'error': 'Blob saved but SQL publication failed.', 'id': '@' + key},
                                'Publish', FAIL),
        'Upload_failed': reply(502, {'error': 'Blob upload failed.', 'id': '@' + key}, 'Create_blob', FAIL)
    }
    if new:
        # The stored source filename lets DIA recover the path after an interrupted upload.
        ops['Publish_failed']['inputs']['body']['recovery'] = 'Delete the pending record before retrying.'
    return ops


def deletion():
    actions = {'Mark_pending': connector('patch', ROW, body={'status': 'DELETE_PENDING', 'updated_at': '@utcNow()'})}
    checks = []
    for kind in ('score', 'video'):
        path = FIRST + "?['" + kind + "_blob_path']"
        # A CIA interrupted between Blob and Publish still has its source filename.
        if kind == 'score':
            path = ("if(and(empty(" + path + "),not(empty(" + FIRST + "?['score_file_name']))),"
                    "concat('library/',string(" + ID + "),'/score/'," + FIRST + "?['score_file_name'])," + path + ")")
        task = 'Delete_' + kind + '_blob'
        actions['Has_' + kind] = branch(
            {'equals': ['@empty(' + path + ')', False]},
            {task: connector('delete', "/datasets/default/files/@{encodeURIComponent(encodeURIComponent(concat('/', " + path + ")))}", blob=True)},
            dependency='Mark_pending')
        checks.append({'or': [
            {'equals': ["@actions('Has_" + kind + "')?['status']", "Succeeded"]},
            {'equals': ["@actions('" + task + "')?['outputs']?['statusCode']", 404]}
        ]})
    actions['Files_removed'] = branch({'and': checks}, {
        'Delete_row': connector('delete', ROW), 'Deleted': reply(204, dependency='Delete_row'),
        'Row_failed': reply(502, {'error': 'SQL deletion failed. Retry deletion.'}, 'Delete_row', FAIL)},
        {'Files_failed': reply(502, {'error': 'Media cleanup incomplete. Retry deletion.'})})
    actions['Files_removed']['runAfter'] = {'Has_score': DONE, 'Has_video': DONE}
    actions['Mark_failed'] = reply(502, {'error': 'Could not start deletion.'}, 'Mark_pending', FAIL)
    return actions


def definitions():
    discover = branch({'equals': ["@triggerOutputs()?['headers']?['x-scorevault-warmup']", '1']},
                      {'Discover_tables': connector('get','/v2/datasets/default,default/tables')})
    listing = connector('get', TABLE, 'Warm_up', queries={'$orderby': 'id desc'})
    listing['runtimeConfiguration'] = {'paginationPolicy': {'minimumItemCount': 5000}}
    create = connector('post', TABLE, body={**fields(META), 'owner_id': "@triggerBody()?['owner_id']",
                                            'status': 'UPLOAD_PENDING',
                                            'score_file_name': "@triggerBody()['file_name']"}, retryPolicy={'type': 'none'})
    ready = {'equals': ['@' + FIRST + "['status']", 'READY']}
    busy = {'Conflict': reply(409, {'error': 'Record is not ready or video already exists.'})}
    return {
        'raa': workflow('GET', 'scores', {
            'Warm_up': discover, 'Get_rows': listing, 'Listed': reply(200, {'value': "@body('Get_rows')['value']"}, 'Get_rows'),
            'Failed_list': reply(502, {'error': 'Cannot load catalogue.'}, 'Get_rows', FAIL)}),
        'cia': workflow('POST', 'scores', {
            'Insert_row': create, 'Insert_failed': reply(502, {'error': 'SQL insert failed.'}, 'Insert_row', FAIL),
            **upload('score')}),
        'ria': workflow('GET', 'scores/{id}', existing({'Read': reply(200, '@' + FIRST)})),
        'uia': workflow('PUT', 'scores/{id}', existing({'Ready': branch(ready, {
            'Update_row': connector('patch', ROW, body={**fields(META + ' ' + MEDIA), 'updated_at': '@utcNow()'}),
            'Updated': reply(200, {'id': '@' + ID}, 'Update_row'),
            'Update_failed': reply(502, {'error': 'SQL update failed.'}, 'Update_row', FAIL)}, busy)})),
        'vup': workflow('POST', 'scores/{id}/video', existing({'Available': branch(
            {'and': [ready, {'equals': ['@empty(' + FIRST + "?['video_blob_path'])", True]}]}, upload('video'), busy)})),
        'dia': workflow('DELETE', 'scores/{id}', existing(deletion()))
    }


if __name__ == '__main__':
    for key, item in definitions().items():
        (DIR / (key + '.json')).write_text(json.dumps(item, indent=2) + '\n')
