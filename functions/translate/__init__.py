import json
import os

import azure.functions as func
import requests

TRANSLATOR_KEY = os.environ.get("TRANSLATOR_KEY", "")
TRANSLATOR_REGION = os.environ.get("TRANSLATOR_REGION", "switzerlandnorth")
TRANSLATOR_ENDPOINT = os.environ.get("TRANSLATOR_ENDPOINT", "https://api.cognitive.microsofttranslator.com")


def main(req: func.HttpRequest) -> func.HttpResponse:
    """Translate score metadata text (en <-> zh-Hans) with Azure AI Translator."""
    if not TRANSLATOR_KEY:
        return func.HttpResponse(json.dumps({"error": "TRANSLATOR_KEY not configured"}), status_code=500, mimetype="application/json")
    try:
        body = req.get_json()
    except ValueError:
        return func.HttpResponse(json.dumps({"error": "invalid JSON"}), status_code=400, mimetype="application/json")
    text = (body.get("text") or "").strip()
    to = body.get("to") or "en"
    if not text or len(text) > 500:
        return func.HttpResponse(json.dumps({"error": "text required (max 500 chars)"}), status_code=400, mimetype="application/json")
    headers = {
        "Ocp-Apim-Subscription-Key": TRANSLATOR_KEY,
        "Ocp-Apim-Subscription-Region": TRANSLATOR_REGION,
        "Content-Type": "application/json",
    }
    try:
        resp = requests.post(f"{TRANSLATOR_ENDPOINT}/translate?api-version=3.0&to={to}", headers=headers, json=[{"text": text}], timeout=20)
        resp.raise_for_status()
        translated = resp.json()[0]["translations"][0]["text"]
    except Exception as exc:  # noqa: BLE001
        return func.HttpResponse(json.dumps({"error": str(exc)}), status_code=502, mimetype="application/json")
    return func.HttpResponse(json.dumps({"text": text, "to": to, "translated": translated}), mimetype="application/json")
