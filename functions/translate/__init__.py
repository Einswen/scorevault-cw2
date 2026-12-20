import os

import azure.functions as func
import requests

from shared import classroom
from shared.accounts import actor
from shared.access import can_see, participant

from shared.api import Problem, body, call, endpoint, response, score_id


def handle(req):
    obj = body(req)
    to = obj.get('to', 'zh-Hans')
    if to not in ('zh-Hans', 'en', 'fr', 'es'):
        raise Problem(400, 'Unsupported target language.')
    ident = score_id(obj.get('id'))
    who = actor(req)
    if obj.get('kind') == 'assignment':
        row = classroom.record(classroom.get(ident))
        if row.get('kind') != 'assignment' or not participant(row, who):
            raise Problem(404, 'Assignment not available.')
        text, trace = row['annotation'], {'operation':'CLASSROOM_RIA'}
    else:
        row, trace = call('ria', ident)
        if row.get('status') != 'READY' or not can_see(row, who):
            raise Problem(404, 'Score not available.')
        text = (row.get('description') or '').strip() or row['title']
    if not os.getenv('TRANSLATOR_KEY'):
        raise Problem(503, 'Translation service unavailable.')
    headers = {'Ocp-Apim-Subscription-Key': os.environ['TRANSLATOR_KEY'],
               'Ocp-Apim-Subscription-Region': os.environ['TRANSLATOR_REGION']}
    base = os.getenv('TRANSLATOR_ENDPOINT', 'https://api.cognitive.microsofttranslator.com')
    try:
        r = requests.post(base.rstrip('/') + '/translate', params={'api-version': '3.0', 'to': to},
                          headers=headers, json=[{'text': text}], timeout=15)
        r.raise_for_status()
        translated = r.json()[0]['translations'][0]['text']
    except (requests.RequestException, ValueError, KeyError, IndexError, TypeError):
        raise Problem(502, 'Translator is temporarily unavailable. The original is unchanged.') from None
    return response({'id': ident, 'source': text, 'translated': translated, 'to': to, 'trace': trace})


def main(req: func.HttpRequest) -> func.HttpResponse:
    return endpoint(handle)(req)
