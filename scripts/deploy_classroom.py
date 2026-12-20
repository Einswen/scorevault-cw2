"""Create or update the six teaching-layer Logic Apps, reusing the existing SQL and Blob connections."""
import json
import sys
from concurrent.futures import ThreadPoolExecutor

from cloud import Cloud
from workflows import DIR
from workflows_classroom import definitions

ROUTES = {
    'classroom_raa': 'classroom',
    'classroom_cia': 'classroom',
    'classroom_ria': 'classroom/{id}',
    'classroom_uia': 'classroom/{id}',
    'classroom_dia': 'classroom/{id}',
    'classroom_upload': 'classroom/upload',
}


def verify():
    for key, item in definitions().items():
        assert json.loads((DIR / (key + '.json')).read_text()) == item, key + ' export is stale'
        assert 'sig=' not in json.dumps(item) and 'subscriptions/' not in json.dumps(item)
    print('Verified classroom definitions against source.')


def publish(cloud, base, key):
    try:
        old = cloud.workflow(key)
    except RuntimeError:
        old = None
    item = definitions()[key]
    if old is None:
        cloud.workflow(key, method='PUT', data={
            'location': base['location'],
            'properties': {'definition': item, 'parameters': base['properties']['parameters'],
                           'state': 'Enabled'}})
    else:
        saved = {k: old['properties'][k] for k in ('definition', 'parameters', 'state')}
        if item != saved['definition']:
            cloud.workflow(key, method='PUT', data={
                'location': old['location'],
                'properties': {**saved, 'definition': item}})
    actual = cloud.workflow(key)['properties']
    assert actual['state'] == 'Enabled' and actual['definition'] == item, key
    from urllib.parse import urlsplit, unquote
    url = urlsplit(cloud.callback(key))
    assert 'sig=' in url.query and '/triggers/library/' in url.path, key
    print(key, url.hostname, unquote(url.path).split('/paths/invoke')[-1], 'verified', flush=True)


if __name__ == '__main__':
    verify()
    if '--apply' in sys.argv:
        cloud = Cloud()
        base = cloud.workflow('dia')
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(lambda key: publish(cloud, base, key), definitions()))
