"""Exercise only a uniquely named test score. Log timings/statuses, never tokens or signed URLs."""
import base64
import hashlib
import json
import sys
import time
import uuid
from datetime import datetime, timezone
from urllib.parse import parse_qs, urlsplit

import requests

from cloud import FUNC, LOCAL, ORIGIN, ROOT

BASE = 'https://' + FUNC + '.azurewebsites.net/api/'
LOG = []
session = requests.Session()
auth = (LOCAL / 'teacher.key').read_text().strip()


def check(method, path, expected, data=None, teacher=False):
    headers = {'Origin': ORIGIN}
    if teacher:
        headers['Authorization'] = 'Bearer ' + auth
    start = time.monotonic()
    for attempt in range(3):
        try:
            res = session.request(method, BASE + path, json=data, headers=headers, timeout=(15,100),allow_redirects=False)
            break
        except requests.RequestException as exc:
            if method != 'GET' or attempt == 2:
                raise RuntimeError(f'{method} {path} transport {type(exc).__name__}') from None
    ms = round((time.monotonic()-start)*1000)
    try:
        result = res.json() if res.content else {}
    except ValueError:
        result = {}
    item = {'method':method,'path':path,'status':res.status_code,'ms':ms,
            'role':'teacher' if teacher else 'reader'}
    if result.get('trace'):
        item.update(result['trace'])
    if method == 'DELETE' and res.status_code == 204 and res.headers.get('X-Workflow-Uri'):
        uri = res.headers['X-Workflow-Uri']
        assert '?' not in uri and uri.endswith('/' + path)
        item.update(operation='DIA',uri=uri,run=res.headers.get('X-Workflow-Run',''))
    LOG.append(item)
    print(method,path,item['role'],res.status_code,ms,'ms',item.get('operation',''),flush=True)
    if res.status_code != expected:
        raise AssertionError(f'{path}: expected {expected} (got {res.status_code})')
    if res.headers.get('Access-Control-Allow-Origin') != ORIGIN:
        raise AssertionError('CORS origin mismatch')
    return result


def file(ext):
    path = ROOT / 'demo' / ('Window-Light.'+ext)
    return {'file_name': path.name, 'file_content':base64.b64encode(path.read_bytes()).decode()}


def download(result, ext):
    url = urlsplit(result['url'])
    qs = parse_qs(url.query)
    assert qs['sp']==['r'] and qs['sr']==['b'] and qs['spr']==['https']
    assert url.hostname == 'stscorevaultb01089110.blob.core.windows.net' and url.path.startswith('/library/')
    try:
        r = session.get(result['url'], timeout=40)
    except requests.RequestException as exc:
        raise RuntimeError('Blob retrieval ' + type(exc).__name__) from None
    digest = hashlib.sha256(r.content).hexdigest()
    assert r.status_code == 200 and r.content == (ROOT/'demo'/('Window-Light.'+ext)).read_bytes()
    print('Verified Blob',ext,len(r.content),'bytes',digest[:12],flush=True)
    LOG.append({'blob':url.path, 'status':200, 'bytes':len(r.content),'sha256':digest,'scope':'read one blob'})
    return result['url']


def evidence():
    stamp = datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')
    path = LOCAL / ('live-'+stamp+'.json')
    safe = json.dumps({'utc':stamp,'events':LOG},indent=2)
    assert 'sig=' not in safe and auth not in safe
    path.write_text(safe+'\n')
    print('Evidence:',path.name,flush=True)


def run():
    title = 'Window Light · ' + uuid.uuid4().hex[:7]
    meta = dict(title=title, composer='ScoreVault Studio', instrument='Piano', genre='Study', difficulty=2,
                key_signature='C major', description='Play the last bar more softly than the first.',
                license_type='ORIGINAL', score_access='PUBLIC', score_evidence='AI-assisted teaching example, study 01')
    video = dict(video_license='ORIGINAL', video_access='PRIVATE', video_evidence='Generated piano example, study 01')
    baseline = check('GET','scores',200)['value']
    assert not any(r['title']==title for r in baseline)
    check('POST','scores',401,meta)
    check('POST','scores',400,{**meta,'title':' '},True)
    check('POST','scores',422,{**meta,'score_evidence':''},True)
    check('GET','scores/0',400)
    check('GET','scores/2147483647',404)
    ident = int(check('POST','scores',201,{**meta,**file('pdf')},True)['id'])
    assert ident not in [int(r['id']) for r in baseline]
    path = 'scores/' + str(ident)
    (LOCAL / 'test-row.json').write_text(json.dumps({'id':ident,'title':title}))
    try:
        check('POST',path+'/video',200,{**video,**file('mp4')},True)
        check('POST',path+'/video',409,{**video,**file('mp4')},True)
        rows = check('GET','scores',200)['value']
        assert len(rows) == len(baseline)+1 and any(r['title']==title for r in rows)
        row = check('GET',path,200)
        assert row['title']==title and row['score_verified'] and not row['video_verified']
        assert 'video_file_name' not in row
        assert 'score_evidence' not in row and 'score_blob_path' not in row
        check('GET',path+'/check',403)
        report = check('GET',path+'/check',200,teacher=True)
        assert report['id'] == ident and len(report['files']) == 2
        for item,ext in zip(report['files'],('pdf','mp4')):
            raw = (ROOT / 'demo' / ('Window-Light.'+ext)).read_bytes()
            assert item['result'] == 'match' and item['bytes_read'] == item['expected_bytes'] == len(raw)
            assert item['actual_sha256'] == item['expected_sha256'] == hashlib.sha256(raw).hexdigest()
        LOG.append({'verified_files':report['files'],'checked_at':report['checked_at']})
        score = download(check('GET',path+'/score',200),'pdf')
        check('GET',path+'/video',403)
        clip = download(check('GET',path+'/video',200,teacher=True),'mp4')
        check('DELETE',path,401)
        check('PUT',path,200,{**meta,**video,'difficulty':3},True)
        readback = check('GET',path,200)
        assert readback['difficulty']==3 and readback['updated_at'] != row['updated_at']
        # Keep file identities across the metadata update and read the new bilingual cue.
        assert readback['score_sha256'] == row['score_sha256']
        assert check('GET',path,200,teacher=True)['video_sha256'] == report['files'][1]['expected_sha256']
        assert readback['description']==meta['description']
        stats = check('GET','stats',200)
        assert stats['total']==len(rows) and stats['with_demo']>=1
        tr = check('POST','translate',200,{'id':ident,'to':'zh-Hans'})
        assert tr['id']==ident and tr['to']=='zh-Hans' and tr['source']==meta['description']
        assert check('GET',path,200)['description']==meta['description']
        assert tr['translated'] != meta['description'] and any('\u4e00'<=c<='\u9fff' for c in tr['translated'])
        LOG.append({'translated':tr['translated'],'total':stats['total'],'with_demo':stats['with_demo']})
        print('Translator:',tr['translated'],flush=True)
    finally:
        # Only remove this test object. Never operate on a pre-existing score.
        owned = check('GET',path,200,teacher=True)
        if owned.get('title')!=title:
            raise RuntimeError("Unexpected title. Refusing to delete.")
        check('DELETE',path,204,teacher=True)
    check('GET',path,404)
    assert {r['id'] for r in check('GET','scores',200)['value']} == {r['id'] for r in baseline}
    for signed in (score,clip):
        try:
            r = session.get(signed,timeout=30)
        except requests.RequestException:
            raise RuntimeError('Retry blob removal check') from None
        assert r.status_code==404, f'Blob status after delete {r.status_code}'
        LOG.append({'blob':urlsplit(signed).path, 'after_delete':r.status_code})
    print('PASS: create, attach, list, read, update, translation, access, deletion and two Blob 404s.')


if __name__=='__main__':
    try:
        if '--exercise' in sys.argv:
            run()
        else:
            print(len(check('GET','scores',200)['value']), 'published scores')
    finally:
        evidence()
