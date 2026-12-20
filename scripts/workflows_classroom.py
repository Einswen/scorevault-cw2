"""Teaching-layer Logic Apps: one generic classroom table plus a video upload path.

The records (users, bindings, assignments, submissions, notifications) share dbo.classroom.
The JSON payload carries kind-specific fields so the workflow set stays small.
"""
import json

from workflows import DIR, after, branch, connector, reply, workflow, FAIL

TABLE = ("/v2/datasets/default,default/tables/@{encodeURIComponent(encodeURIComponent("
         "'[dbo].[classroom]'))}/items")
ID = "int(triggerOutputs()['relativePathParameters']['id'])"
NEW = "body('Insert_row')['id']"
ROW = TABLE + "/@{" + ID + "}"
CREATED = TABLE + "/@{" + NEW + "}"
FIRST = "first(body('Find_entry')['value'])"
ENTRY_FIELDS = ('kind', 'owner_id', 'ref_id', 'status', 'payload')


def entry_fields():
    return {k: "@triggerBody()?['" + k + "']" for k in ENTRY_FIELDS}


def existing(actions):
    return {
        'Find_entry': connector('get', TABLE, queries={'$filter': 'id eq @{' + ID + '}', '$top': 1}),
        'Found': branch({'equals': ['@empty(' + FIRST + ')', False]}, actions,
                        {'Not_found': reply(404, {'error': 'Entry not found.'})}, 'Find_entry'),
        'Lookup_failed': reply(502, {'error': 'SQL lookup failed.'}, 'Find_entry', FAIL),
    }


def upload():
    name = "@{concat('submissions/', string(body('Insert_row')['id']), '/video/', triggerBody()?['file_name'])}"
    path = "@{concat('library/submissions/', string(body('Insert_row')['id']), '/video/', triggerBody()?['file_name'])}"
    return {
        'Insert_row': connector('post', TABLE, retryPolicy={'type': 'none'}, body={
            **entry_fields(), 'file_name': "@triggerBody()?['file_name']"}),
        'Insert_failed': reply(502, {'error': 'SQL insert failed.'}, 'Insert_row', FAIL),
        'Create_blob': connector('post', '/datasets/default/files', 'Insert_row', blob=True,
                                 queries={'folderPath': 'library', 'name': name},
                                 body="@base64ToBinary(triggerBody()['file_content'])"),
        'Publish': connector('patch', CREATED, 'Create_blob', body={
            'status': 'submitted', 'blob_path': path, 'file_sha256': "@triggerBody()?['file_sha256']",
            'file_bytes': "@triggerBody()?['file_bytes']", 'updated_at': '@utcNow()'}),
        'Saved': reply(201, {'id': '@' + NEW, 'media': 'video'}, 'Publish'),
        'Publish_failed': reply(502, {'error': 'Blob saved but SQL publication failed.', 'id': '@' + NEW},
                                'Publish', FAIL),
        'Upload_failed': reply(502, {'error': 'Blob upload failed.', 'id': '@' + NEW}, 'Create_blob', FAIL),
    }


def definitions():
    # Only use one of the known SQL enum values. Never concatenate arbitrary query text.
    kind = "triggerOutputs()?['queries']?['kind']"
    predicate = ("@if(contains(createArray('user','binding','assignment','submission','notification'),"
                 "coalesce(" + kind + ",'')),concat('kind eq '''," + kind + ",''''),'id gt 0')")
    listing = connector('get', TABLE, queries={'$orderby': 'id desc', '$filter': predicate})
    listing['runtimeConfiguration'] = {'paginationPolicy': {'minimumItemCount': 5000}}
    return {
        'classroom_raa': workflow('GET', 'classroom', {
            'Get_rows': listing,
            'Listed': reply(200, {'value': "@body('Get_rows')['value']"}, 'Get_rows'),
            'Failed_list': reply(502, {'error': 'Cannot load classroom entries.'}, 'Get_rows', FAIL)}),
        'classroom_cia': workflow('POST', 'classroom', {
            'Insert_row': connector('post', TABLE, retryPolicy={'type': 'none'}, body=entry_fields()),
            'Created': reply(201, {'id': '@' + NEW}, 'Insert_row'),
            'Insert_failed': reply(502, {'error': 'SQL insert failed.'}, 'Insert_row', FAIL)}),
        'classroom_ria': workflow('GET', 'classroom/{id}', existing({
            'Read': reply(200, '@' + FIRST)})),
        'classroom_uia': workflow('PUT', 'classroom/{id}', existing({
            'Update_row': connector('patch', ROW, body={
                **entry_fields(), 'updated_at': '@utcNow()'}),
            'Updated': reply(200, {'id': '@' + ID}, 'Update_row'),
            'Update_failed': reply(502, {'error': 'SQL update failed.'}, 'Update_row', FAIL)})),
        'classroom_dia': workflow('DELETE', 'classroom/{id}', existing({
            'Delete_row': connector('delete', ROW),
            'Deleted': reply(204, dependency='Delete_row'),
            'Delete_failed': reply(502, {'error': 'SQL delete failed.'}, 'Delete_row', FAIL)})),
        'classroom_upload': workflow('POST', 'classroom/upload', upload()),
    }


if __name__ == '__main__':
    for key, item in definitions().items():
        (DIR / (key + '.json')).write_text(json.dumps(item, indent=2) + '\n')
    print('Wrote', len(definitions()), 'classroom workflows')
