"""Publish only the five validated files. The agent keeps credentials outside Git and the artifact."""
import hashlib
import os
import sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

from azure.storage.blob import BlobServiceClient, ContentSettings

from cloud import Cloud, ROOT, STORAGE

FILES = {'app.js':'application/javascript', 'config.js':'application/javascript', 'styles.css':'text/css',
         'api.json':'application/json', 'index.html':'text/html'}


def deploy(directory):
    assert {p.name for p in directory.iterdir()} == set(FILES)
    for name in FILES:
        assert (directory / name).read_bytes() == (ROOT/'frontend'/name).read_bytes()
    client = BlobServiceClient.from_connection_string(Cloud().settings()['AzureWebJobsStorage'],
                                                       connection_timeout=12,read_timeout=30,retry_total=3)
    assert client.account_name == STORAGE

    def publish(name):
        content = (directory / name).read_bytes()
        blob = client.get_blob_client('$web',name)
        blob.upload_blob(content,overwrite=True,content_settings=ContentSettings(
            content_type=FILES[name]+'; charset=utf-8',cache_control='no-cache, must-revalidate'))
        if blob.download_blob().readall()!=content:
            raise RuntimeError('Deployment mismatch in '+name)
        print(name,hashlib.sha256(content).hexdigest()[:16],'verified',flush=True)

    with ThreadPoolExecutor(3) as pool:
        list(pool.map(publish,[n for n in FILES if n!='index.html']))
    publish('index.html')


if __name__=='__main__':
    if os.getenv('BUILD_BUILDID') and (os.getenv('BUILD_SOURCEBRANCH')!='refs/heads/main' or
            not os.getenv('SV_RELEASE_SHA') or os.getenv('SV_RELEASE_SHA')!=os.getenv('BUILD_SOURCEVERSION')):
        raise SystemExit('This agent was not authorised for that commit.')
    try:
        deploy(Path(sys.argv[1]))
    except Exception as exc:
        print('Release failed:',type(exc).__name__,getattr(exc,'error_code',''),file=sys.stderr)
        sys.exit(1)
