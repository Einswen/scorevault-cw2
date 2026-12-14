import json
import os
from collections import Counter

import azure.functions as func
import requests

app = func.FunctionApp(http_auth_level=func.AuthLevel.ANONYMOUS)

RAA_URL = os.environ.get("RAA_URL", "")
TRANSLATOR_KEY = os.environ.get("TRANSLATOR_KEY", "")
TRANSLATOR_REGION = os.environ.get("TRANSLATOR_REGION", "uksouth")
TRANSLATOR_ENDPOINT = os.environ.get("TRANSLATOR_ENDPOINT", "https://api.cognitive.microsofttranslator.com")


@app.route(route="stats", methods=["GET"])
def stats(req: func.HttpRequest) -> func.HttpResponse:
    """Aggregate the ScoreVault catalogue: counts by instrument and licence."""
    if not RAA_URL:
        return func.HttpResponse(
            json.dumps({"error": "RAA_URL not configured"}), status_code=500,
            mimetype="application/json")
    try:
        resp = requests.get(RAA_URL, timeout=20)
        resp.raise_for_status()
        data = resp.json()
        items = data.get("value", data) if isinstance(data, dict) else data
    except Exception as exc:  # noqa: BLE001
        return func.HttpResponse(
            json.dumps({"error": str(exc)}), status_code=502,
            mimetype="application/json")

    by_instrument = Counter(i.get("instrument") or "Unknown" for i in items)
    by_license = Counter(i.get("license_type") or "Unknown" for i in items)
    return func.HttpResponse(
        json.dumps({
            "total": len(items),
            "by_instrument": dict(by_instrument),
            "by_license": dict(by_license),
        }),
        mimetype="application/json")


@app.route(route="translate", methods=["POST"])
def translate(req: func.HttpRequest) -> func.HttpResponse:
    """Translate score metadata text (en <-> zh-Hans) with Azure AI Translator."""
    if not TRANSLATOR_KEY:
        return func.HttpResponse(
            json.dumps({"error": "TRANSLATOR_KEY not configured"}), status_code=500,
            mimetype="application/json")
    try:
        body = req.get_json()
    except ValueError:
        return func.HttpResponse(json.dumps({"error": "invalid JSON"}), status_code=400,
                                 mimetype="application/json")

    text = (body.get("text") or "").strip()
    to = body.get("to") or "en"
    if not text or len(text) > 500:
        return func.HttpResponse(
            json.dumps({"error": "text required (max 500 chars)"}), status_code=400,
            mimetype="application/json")

    url = f"{TRANSLATOR_ENDPOINT}/translate?api-version=3.0&to={to}"
    headers = {
        "Ocp-Apim-Subscription-Key": TRANSLATOR_KEY,
        "Ocp-Apim-Subscription-Region": TRANSLATOR_REGION,
        "Content-Type": "application/json",
    }
    try:
        resp = requests.post(url, headers=headers, json=[{"text": text}], timeout=20)
        resp.raise_for_status()
        translated = resp.json()[0]["translations"][0]["text"]
    except Exception as exc:  # noqa: BLE001
        return func.HttpResponse(json.dumps({"error": str(exc)}), status_code=502,
                                 mimetype="application/json")

    return func.HttpResponse(json.dumps({"text": text, "to": to, "translated": translated}),
                             mimetype="application/json")
