import json
import os
from collections import Counter

import azure.functions as func
import requests

RAA_URL = os.environ.get("RAA_URL", "")


def main(req: func.HttpRequest) -> func.HttpResponse:
    """Aggregate the ScoreVault catalogue: counts by instrument and licence."""
    if not RAA_URL:
        return func.HttpResponse(json.dumps({"error": "RAA_URL not configured"}), status_code=500, mimetype="application/json")
    try:
        resp = requests.get(RAA_URL, timeout=20)
        resp.raise_for_status()
        data = resp.json()
        items = data.get("value", data) if isinstance(data, dict) else data
    except Exception as exc:  # noqa: BLE001
        return func.HttpResponse(json.dumps({"error": str(exc)}), status_code=502, mimetype="application/json")
    return func.HttpResponse(json.dumps({
        "total": len(items),
        "by_instrument": dict(Counter(i.get("instrument") or "Unknown" for i in items)),
        "by_license": dict(Counter(i.get("license_type") or "Unknown" for i in items)),
    }), mimetype="application/json")
