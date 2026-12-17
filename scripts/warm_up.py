"""Check the running website's API after restoring the Azure SQL database."""
import time
import requests
from cloud import Cloud,FUNC,ORIGIN,SITE


def ready():
    cloud = Cloud()
    try:
        cloud.arm(SITE + '/syncfunctiontriggers', 'POST')
    except RuntimeError:
        print('Function host may still be starting.')
    route = cloud.callback('raa')
    for attempt in range(12):
        try:
            r = requests.get(route,headers={'x-scorevault-warmup':'1'},timeout=(10,50))
            print('Logic Apps list:', r.status_code,flush=True)
            if r.status_code == 200 and isinstance(r.json().get('value'),list):
                public = requests.get('https://' + FUNC + '.azurewebsites.net/api/scores',
                                      headers={'Origin':ORIGIN},timeout=(12,70))
                if public.status_code == 200 and isinstance(public.json().get('value'),list):
                    print('Ready:',len(public.json()['value']),'scores on',ORIGIN)
                    return
        except (ValueError,requests.RequestException):
            print('Waiting for catalogue…',flush=True)
        time.sleep(5)
    raise RuntimeError('SQL or website route not ready. Inspect RAA run history before recording.')


if __name__=='__main__':
    ready()
