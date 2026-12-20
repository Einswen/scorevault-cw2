import json
import unittest
from unittest.mock import patch

import azure.functions as func
import catalogue
import teaching
import translate
from shared import classroom
from shared.access import can_see, can_manage, participant, present
from shared.media import metadata
from test_service import ROW, BASE, req

TEACHER = dict(id=3, role="teacher")
STUDENT = dict(id=7, role="student")
ADMIN = dict(id=8, role="admin")
PRIVATE = dict(ROW, owner_id=7, score_access="PRIVATE")
PUBLIC = dict(ROW, owner_id=7, video_license="LICENSED", video_evidence="Author")
PEOPLE = dict(teacher_id=3, student_id=7)
SUB = dict(id=20, kind="submission", owner_id=7, ref_id=11, status="reviewed",
           payload=json.dumps(dict(PEOPLE, status="submitted")), file_name="practice.mp4",
           blob_path="library/submissions/20/video/practice.mp4", file_sha256="f"*64)


def request(kind, method='GET', ident=None, data=None):
    return func.HttpRequest(method, 'https://example.test', params={}, headers={},
                            route_params=dict(kind=kind, id=ident), body=json.dumps(data or {}).encode())


class Studio(unittest.TestCase):
    def test_public_visible_and_moderated(self):
        for who in (None, STUDENT, TEACHER, ADMIN):
            self.assertTrue(can_see(PUBLIC, who))
            self.assertEqual(can_manage(PUBLIC, who), who in (STUDENT, ADMIN))

    def test_private_owner_only(self):
        for who in (None, STUDENT, TEACHER, ADMIN):
            self.assertEqual(can_see(PRIVATE, who), who == STUDENT)
            self.assertEqual(can_manage(PRIVATE, who), who == STUDENT)

    def test_teacher_cannot_claim_unowned_score(self):
        self.assertFalse(can_manage(ROW, TEACHER))

    def test_demo_metadata_hidden(self):
        for who in (TEACHER, None, ADMIN):
            public = present(PUBLIC, who)
            self.assertNotIn('video_file_name', public)
            self.assertNotIn('video_evidence', public)

    @patch('catalogue.call', return_value=(PUBLIC, {}))
    def test_private_demo_excludes_admin_and_teacher(self, api):
        for user in (ADMIN, TEACHER):
            with patch('catalogue.actor',return_value=user):
                self.assertEqual(catalogue.main(req(id=9, asset='video')).status_code,403)

    def test_edit_preserves_recording(self):
        edited = metadata(dict(BASE, difficulty=3), PUBLIC)
        self.assertEqual(edited['video_license'], 'LICENSED')
        self.assertEqual(edited['video_access'], 'PRIVATE')
        self.assertEqual(edited['video_evidence'], 'Author')
        self.assertEqual(edited['difficulty'],3)

    def test_hide_score_also_hides_video(self):
        self.assertEqual(metadata(dict(BASE,score_access='PRIVATE'),dict(PUBLIC,video_access='PUBLIC'))['video_access'],'PRIVATE')

    @patch('catalogue.classroom.lists',return_value=[dict(kind='assignment',ref_id=9)])
    @patch('catalogue.call',return_value=(PUBLIC,{}))
    @patch('catalogue.actor',return_value=STUDENT)
    def test_protect_assigned_score(self,*_):
        for method in ('DELETE','PUT'):
            self.assertEqual(catalogue.main(req(method,dict(BASE,score_access='PRIVATE'),id=9)).status_code,409)

    @patch('teaching.actor_or_401', return_value=ADMIN)
    @patch('teaching.classroom.lists')
    def test_admin_cannot_open_or_change_homework(self, listing, actor):
        for kind,method in [('assignments','GET'), ('submissions','PUT'),('submission-video','GET'),
                            ('assignments','DELETE'), ('bindings','GET')]:
            self.assertEqual(teaching.main(request(kind,method,'20')).status_code,403)
        listing.assert_not_called()

    def test_submission_participants(self):
        entry = classroom.record(SUB)
        self.assertTrue(participant(entry,STUDENT))
        self.assertTrue(participant(entry,TEACHER))
        for user in (ADMIN, None, dict(id=2,role='teacher'), dict(id=4,role='student')):
            self.assertFalse(participant(entry,user))

    def test_canonical_review_status(self):
        self.assertEqual(classroom.record(SUB)['status'],'reviewed')

    @patch('translate.call',return_value=(PRIVATE,{}))
    @patch('translate.requests.post')
    def test_translation_cannot_read_private_notes(self, post, lookup):
        self.assertEqual(translate.main(req('POST',{'id':9})).status_code,404)
        post.assert_not_called()

    @patch('translate.actor',return_value=ADMIN)
    @patch('translate.classroom.get',return_value=dict(SUB, kind='assignment'))
    @patch('translate.requests.post')
    def test_admin_translation_cannot_read_annotation(self,post,*_):
        self.assertEqual(translate.main(req('POST',{'id':20,'kind':'assignment'})).status_code,404)
        post.assert_not_called()

    @patch('teaching.actor_or_401',return_value=TEACHER)
    @patch('teaching.all_records',side_effect=[[dict(STUDENT,kind='user')],[dict(kind='binding',owner_id=7,ref_id=3,status='active')]])
    @patch('teaching.call',return_value=(PRIVATE,{}))
    def test_reject_private_homework(self,*_):
        result=teaching.main(request('assignments','POST',data=dict(student_id=7,score_id=9,annotation='Slowly')))
        self.assertEqual(result.status_code,409)
