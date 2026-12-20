from collections import Counter

import azure.functions as func

from shared.api import catalogue, endpoint, response


def handle(req):
    rows, trace = catalogue()
    rows = [r for r in rows if r.get('score_access') == 'PUBLIC']
    videos = [r for r in rows if r.get('video_sha256') and r.get('video_access') == 'PUBLIC']
    return response({
        'total': len(rows),
        'by_instrument': dict(Counter(r.get('instrument') or 'Unknown' for r in rows)),
        'by_license': dict(Counter(r['license_type'] for r in rows)),
        'with_demo': len(videos),
        'public_scores': sum(bool(r.get('score_sha256')) and r.get('score_access') == 'PUBLIC' for r in rows),
        'trace': trace
    })


def main(req: func.HttpRequest) -> func.HttpResponse:
    return endpoint(handle)(req)
