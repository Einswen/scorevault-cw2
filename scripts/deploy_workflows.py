"""Apply the six checked-in definitions to existing Logic Apps. Preserve connector bindings."""
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit, unquote

from cloud import Cloud, LOCAL
from workflows import DIR, definitions


def verify():
    for key, item in definitions().items():
        assert json.loads((DIR / (key + '.json')).read_text()) == item, key + ' export is stale'
        assert 'sig=' not in json.dumps(item) and 'subscriptions/' not in json.dumps(item)
    print('Verified all six definitions against source.')


def publish(cloud, key):
    old = cloud.workflow(key)
    saved = {k: old['properties'][k] for k in ('definition', 'parameters', 'state')}
    before = {'location': old['location'], 'properties': saved}
    if 'manual' in saved['definition']['triggers']:
        (LOCAL / ('prior-' + key + '.json')).write_text(json.dumps(before, indent=2))
    item = definitions()[key]
    if item != saved['definition']:
        cloud.workflow(key, method='PUT', data={'location': old['location'],
                       'properties': {**saved, 'definition': item}})
    actual = cloud.workflow(key)['properties']
    assert actual['state'] == 'Enabled' and actual['definition'] == item, key
    url = urlsplit(cloud.callback(key))
    assert 'sig=' in url.query and '/triggers/library/' in url.path
    print(key, url.hostname, unquote(url.path).split('/paths/invoke')[-1], 'verified', flush=True)


if __name__ == '__main__':
    verify()
    if '--apply' in sys.argv:
        LOCAL.mkdir(mode=0o700, exist_ok=True)
        cloud = Cloud()
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(lambda key: publish(cloud, key), definitions()))
