import base64
import hashlib
import json
import os
import unittest
from unittest.mock import Mock, patch

from azure.core.exceptions import ResourceNotFoundError
import azure.functions as func
import catalogue
import stats
import translate
from shared.api import Problem, call, score_id
from shared.media import attachment, issue, metadata

BASE = dict(title='First light', composer='Studio', instrument='Piano', license_type='ORIGINAL',
            score_access='PUBLIC', score_evidence='Teaching study', difficulty=2)
FILE = dict(file_name='study.pdf', file_content=base64.b64encode(b'%PDF-1.7\n%%EOF').decode())
ROW = dict(BASE, id=9, status='READY', score_file_name='study.pdf', score_blob_path='library/9/score/study.pdf',
           score_bytes=14, score_sha256='a'*64, video_file_name='v.mp4', video_access='PRIVATE')


def req(method='GET', data=None, id=None, asset=None, token=None):
    return func.HttpRequest(method, 'https://example.test/api/scores',
                            headers={'Authorization':'Bearer '+token} if token else {}, params={},
                            route_params={k: str(v) for k,v in {'id':id,'asset':asset}.items() if v is not None},
                            body=json.dumps(data).encode())


@patch.dict(os.environ, {'TEACHER_HASH':hashlib.sha256(b'test-only').hexdigest(),
                         'TRANSLATOR_KEY':'test','TRANSLATOR_REGION':'test'})
class Contract(unittest.TestCase):
    def test_invalid_ids(self):
        for value in ('', 0, -1, '7.8', '2 or 1', '01', '9'*16, True):
            with self.assertRaises(Problem):
                score_id(value)

    def test_metadata(self):
        for patch_data in ({'title':' '}, {'composer':7}, {'difficulty':0}, {'difficulty':True},
                           {'score_access':'PRIVATE','score_evidence':''}, {'score_access':'everybody'}):
            with self.assertRaises(Problem):
                metadata({**BASE, **patch_data})
        self.assertEqual(metadata(BASE)['difficulty'], 2)

    def test_file_contract(self):
        for name in ('../a.pdf', 'a#b.pdf','bad.exe','wrong.png','file.mp4'):
            with self.assertRaises(Problem):
                attachment({**FILE,'file_name':name},'score')
        for data in ('!bad', 'AAAA', 'a' * (8*1024*1024+4)):
            with self.assertRaises(Problem):
                attachment({**FILE,'file_content':data},'score')
        self.assertEqual(attachment(FILE, 'score')['file_bytes'],14)

    def test_no_anonymous_write(self):
        for method in ('POST','PUT','DELETE'):
            self.assertEqual(catalogue.main(req(method)).status_code,401)
        self.assertEqual(catalogue.main(req(token='wrong')).status_code,401)

    @patch('catalogue.call',return_value=({'id':9},{}))
    def test_teacher_create(self, invoke):
        r = catalogue.main(req('POST',{**BASE,**FILE},token='test-only'))
        self.assertEqual(r.status_code,201)
        self.assertEqual(invoke.call_args.args[0], 'cia')
        self.assertEqual(len(invoke.call_args.kwargs['payload']['file_sha256']), 64)

    @patch('catalogue.call',return_value=(ROW,{}))
    def test_private_video_denied(self, invoke):
        self.assertEqual(catalogue.main(req(id=9,asset='video')).status_code,403)
        self.assertNotIn(b'score_evidence',catalogue.main(req(id=9)).get_body())
        self.assertNotIn(b'blob_path',catalogue.main(req(id=9,token='test-only')).get_body())

    @patch('catalogue.call')
    def test_check_is_teacher_only(self, invoke):
        self.assertEqual(catalogue.main(req(id=9, asset='check')).status_code, 403)
        invoke.assert_not_called()

    @patch.dict(os.environ, {'AzureWebJobsStorage': 'test'})
    @patch('shared.media.BlobClient.from_connection_string')
    @patch('catalogue.call')
    def test_check_two_files_and_wrong_content_of_equal_length(self, invoke, create):
        raw = b'ABCD'
        digest = hashlib.sha256(raw).hexdigest()
        invoke.return_value = (dict(ROW, score_bytes=4, score_sha256=digest,
                                    video_bytes=4, video_sha256=digest, video_evidence='Synth',
                                    video_license='ORIGINAL', video_blob_path='library/9/video/v.mp4'), {})
        client = create.return_value
        client.download_blob.return_value.chunks.side_effect = [[b'AB',b'CD'],[b'ABCE']]
        res = catalogue.main(req(id=9,asset='check',token='test-only'))
        self.assertEqual(res.status_code,200)
        files = json.loads(res.get_body())['files']
        self.assertEqual([r['result'] for r in files],['match','mismatch'])
        self.assertEqual(files[0]['actual_sha256'],digest)
        self.assertEqual(files[1]['path'],'library/9/video/v.mp4')
        client.download_blob.assert_called_with(offset=0,length=5)
        self.assertNotIn(b'url',res.get_body())
        self.assertNotIn(b'Synth',res.get_body())

    @patch.dict(os.environ, {'AzureWebJobsStorage': 'test'})
    @patch('shared.media.BlobClient.from_connection_string')
    @patch('catalogue.call')
    def test_check_missing_and_oversized_files(self, invoke, create):
        row = dict(ROW,video_file_name=None)
        invoke.return_value = (row,{})
        create.return_value.download_blob.side_effect = ResourceNotFoundError()
        result = catalogue.main(req(id=9,asset='check',token='test-only'))
        self.assertEqual(json.loads(result.get_body())['files'][0]['result'],'missing')
        row['score_bytes'] = 6*1024**2+1
        self.assertEqual(catalogue.main(req(id=9,asset='check',token='test-only')).status_code,409)
        self.assertEqual(create.return_value.download_blob.call_count,1)

    @patch('catalogue.call')
    @patch.dict(os.environ, {'DIA_URL':'https://example.logic.azure.com/scores/{id}?sig=fixture'})
    @patch('shared.api.requests.request')
    @patch('catalogue.classroom.lists', return_value=[])
    def test_delete_keeps_204_body_empty_and_exposes_safe_run(self, lookup, request, invoke):
        request.return_value=Mock(status_code=204,headers={'x-ms-workflow-run-id':'run-03'})
        invoke.side_effect=[(ROW,{}),({}, {'uri':'https://example.logic.azure.com/scores/9','run':'run-03'})]
        result=catalogue.main(req('DELETE',id=9,token='test-only'))
        self.assertEqual(result.status_code,204)
        self.assertFalse(result.get_body())
        self.assertEqual(result.headers['X-Workflow-Uri'],'https://example.logic.azure.com/scores/9')
        self.assertEqual(result.headers['X-Workflow-Run'],'run-03')

    @patch('translate.call',return_value=(dict(ROW,description='Softer here.'),{}))
    @patch('translate.requests.post')
    def test_translation_uses_the_saved_note_and_survives_service_failure(self, post, lookup):
        post.return_value.json.return_value=[{'translations':[{'text':'更轻。'}]}]
        data={'id':9,'to':'zh-Hans','text':'client input'}
        result=json.loads(translate.main(req('POST',data)).get_body())
        self.assertEqual((result['id'], result['source'], result['translated']), (9,'Softer here.','更轻。'))
        post.return_value.json.return_value=[]
        self.assertEqual(translate.main(req('POST',data)).status_code,502)

    def test_unverified_assets(self):
        for values in ({'status':'DELETE_PENDING'}, {'score_blob_path':'library/1/score/study.pdf'},
                       {'score_evidence':None}, {'score_sha256':None}):
            with self.assertRaises(Problem):
                issue({**ROW, **values}, 'score', True)

    @patch('stats.catalogue',return_value=([ROW],{}))
    def test_stats(self, lookup):
        r = json.loads(stats.main(req()).get_body())
        self.assertEqual((r['total'],r['public_scores'],r['by_instrument']), (1,1,{'Piano':1}))

    @patch('translate.call',return_value=(ROW,{}))
    @patch('translate.requests.post')
    def test_translate_saved_title(self, post, lookup):
        post.return_value.json.return_value=[{'translations':[{'text':'晨光'}]}]
        r = translate.main(req('POST',{'id':9,'text':'untrusted input'}))
        self.assertEqual(json.loads(r.get_body())['translated'],'晨光')
        self.assertEqual(post.call_args.kwargs['json'],[{'text':ROW['title']}])
        self.assertEqual(translate.main(req('POST',{'id':9,'to':'xx'})).status_code,400)

    @patch.dict(os.environ, {'RIA_URL':'https://example.logic.azure.com/scores/{id}?sig=fixture'})
    @patch('shared.api.requests.request')
    def test_signature_redacted_and_failure_propagated(self, request):
        request.return_value=Mock(status_code=200,headers={})
        request.return_value.json.return_value=ROW
        self.assertEqual(call('ria',9)[1]['uri'],'https://example.logic.azure.com/scores/9')
        request.return_value.status_code=404
        self.assertEqual(catalogue.main(req(id=9)).status_code,404)
        request.return_value.status_code=502
        self.assertNotIn(b'fixture',catalogue.main(req(id=9)).get_body())
