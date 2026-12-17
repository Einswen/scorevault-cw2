"""Management-plane calls for the existing coursework resource group, with redacted errors."""
import json
import subprocess
import sys
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / '.local'
RG = 'rg-scorevault-cw2'
FUNC = 'func-scorevault-b01089110'
SITE = 'Microsoft.Web/sites/' + FUNC
STORAGE = 'stscorevaultb01089110'
ORIGIN = 'https://' + STORAGE + '.z55.web.core.windows.net'
WF = 'Microsoft.Logic/workflows/scorevault-'


class Cloud:
    def __init__(self):
        az = ROOT / '.venv/bin/az'
        if not az.exists():
            az = Path(sys.executable).parent / 'az'
        sub, token = subprocess.check_output([str(az) if az.exists() else 'az', 'account', 'get-access-token',
                                              '--query', '[subscription,accessToken]', '-o', 'tsv'], text=True).split()
        self.base = f'https://management.azure.com/subscriptions/{sub}/resourceGroups/{RG}/providers/'
        self.headers = {'Authorization': 'Bearer ' + token}

    def arm(self, path, method='GET', data=None, version='2023-12-01'):
        url = self.base + path + '?api-version=' + version
        for attempt in range(4):
            try:
                r = requests.request(method, url, headers=self.headers, json=data, timeout=(12, 45))
                if r.status_code not in (429, 502, 503, 504) or attempt == 3:
                    break
            except requests.RequestException:
                if attempt == 3:
                    raise RuntimeError(f"Connection failed for {path}") from None
        if not r.ok:
            try:
                err = r.json()['error']
                if path.startswith(WF) and method == 'PUT' and 'sig=' not in err.get('message', ''):
                    print(err['message'][:500], file=sys.stderr)
                code = err.get('code', 'error')
            except (ValueError, KeyError, TypeError):
                code = 'error'
            raise RuntimeError(f'{method} {path} HTTP {r.status_code} {code}')
        return r.json() if r.content else {}

    def workflow(self, key, suffix='', method='GET', data=None):
        return self.arm(WF + key + suffix, method, data, '2019-05-01')

    def settings(self):
        return self.arm(SITE + '/config/appsettings/list', 'POST')['properties']

    def callback(self, name):
        from urllib.parse import urlsplit
        cb = self.workflow(name, '/triggers/library/listCallbackUrl', 'POST')
        url = urlsplit(cb['value'])
        route = cb['relativePath'].lstrip('/')
        return url._replace(path=url.path.split('/paths/invoke')[0] + '/paths/invoke/' + route).geturl()
