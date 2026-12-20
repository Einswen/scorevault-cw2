"""Deploy a tested Linux Python 3.11 package to the existing consumption plan."""
import hashlib
import json
import os
import secrets
import sys
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

from azure.core.exceptions import ResourceExistsError
from azure.storage.blob import BlobServiceClient, BlobSasPermissions, generate_blob_sas

from cloud import Cloud, LOCAL, ORIGIN, ROOT, SITE, STORAGE
from workflows import definitions
from workflows_classroom import definitions as classroom_definitions


def package():
    vendor = LOCAL / 'build/.python_packages/lib/site-packages'
    if not (vendor / 'azure/storage/blob').is_dir():
        raise SystemExit('Install Linux dependencies first. See README.')
    path = LOCAL / 'scorevault.zip'
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as archive:
        for base, folder in [(LOCAL / 'build', vendor), (ROOT / 'functions', ROOT / 'functions')]:
            for f in folder.rglob('*'):
                rel = f.relative_to(base)
                if (not f.is_file() or '__pycache__' in f.parts or f.suffix == '.pyc' or
                    (base == ROOT / 'functions' and (rel.parts[0].startswith('.') or f.name == 'local.settings.json'))):
                    continue
                os.chmod(f, 0o644)
                archive.write(f, rel.as_posix())
    with zipfile.ZipFile(path) as archive:
        assert archive.testzip() is None
        assert set(['host.json', 'catalogue/function.json', 'translate/function.json', 'stats/function.json',
                    'shared/api.py', 'shared/media.py', 'review/function.json', 'review/__init__.py']) <= set(archive.namelist())
    print('Validated function package', path.stat().st_size, 'bytes', flush=True)
    return path


def deploy(path):
    client = Cloud()
    definitions_all = {**definitions(), **classroom_definitions()}
    names = list(definitions_all)
    with ThreadPoolExecutor(5) as pool:
        callbacks = dict(zip(names, pool.map(client.callback, names)))
    settings = client.settings()
    service = BlobServiceClient.from_connection_string(settings['AzureWebJobsStorage'],
                                                       connection_timeout=15, read_timeout=45, retry_total=4,
                                                       max_single_put_size=512*1024, max_block_size=512*1024)
    assert service.account_name == STORAGE
    try:
        service.create_container('library')
    except ResourceExistsError:
        pass
    assert not service.get_container_client('library').get_container_properties().public_access
    for name, url in callbacks.items():
        assert '/triggers/library/paths/invoke/' in url, name
        settings[name.upper() + '_URL'] = url
    if not settings.get('SESSION_SECRET'):
        settings['SESSION_SECRET'] = secrets.token_urlsafe(32)
    teacher = LOCAL / 'teacher.key'
    if not teacher.exists():
        if 'TEACHER_HASH' in settings:
            raise RuntimeError('Local teacher key missing. Restore it before republishing.')
        with os.fdopen(os.open(teacher, os.O_CREAT | os.O_WRONLY | os.O_EXCL, 0o600), 'w') as f:
            f.write(secrets.token_urlsafe(32))
    digest = hashlib.sha256(teacher.read_bytes().strip()).hexdigest()
    assert settings.get('TEACHER_HASH', digest) == digest
    settings['TEACHER_HASH'] = digest
    name = 'cw2-' + hashlib.sha256(path.read_bytes()).hexdigest()[:20] + '.zip'
    blob = service.get_blob_client('function-releases', name)
    try:
        with path.open('rb') as f:
            if not blob.exists():
                blob.upload_blob(f, overwrite=False, max_concurrency=4,
                                 progress_hook=lambda done, total: print("Uploaded", done, "of", total, flush=True))
    except ResourceExistsError:
        pass
    assert blob.get_blob_properties().size == path.stat().st_size
    token = generate_blob_sas(account_name=service.account_name, container_name='function-releases',
                              blob_name=name, account_key=service.credential.account_key, protocol='https',
                              permission=BlobSasPermissions(read=True), expiry=datetime.now(timezone.utc)+timedelta(days=120))
    settings['WEBSITE_RUN_FROM_PACKAGE'] = blob.url + '?' + token
    client.arm(SITE + '/config/appsettings', 'PUT', {'properties': settings})
    config = client.arm(SITE + '/config/web')['properties']
    cors = config.get('cors') or {}
    origins = set(cors.get('allowedOrigins') or [])
    origins.add(ORIGIN)
    origins.discard('*')
    client.arm(SITE + '/config/web', 'PUT', {'properties': {'cors': {'allowedOrigins': sorted(origins),
                                                                    'supportCredentials': False}}})
    live = client.settings()
    assert all(live[k] == settings[k] for k in ['WEBSITE_RUN_FROM_PACKAGE','TEACHER_HASH',*[n.upper()+'_URL' for n in names]])
    print('Cloud settings match release', name, 'with private library and scoped CORS.')


if __name__ == '__main__':
    package_path = package()
    if '--apply' in sys.argv:
        try:
            deploy(package_path)
        except Exception as exc:
            print('Deployment failed at', exc.__traceback__.tb_next.tb_lineno if exc.__traceback__.tb_next else '?',
                  type(exc).__name__, getattr(exc, 'error_code', ''), file=sys.stderr)
            sys.exit(1)
