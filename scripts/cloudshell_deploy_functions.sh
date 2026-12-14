#!/usr/bin/env bash
# Run this inside Azure Cloud Shell (portal -> Cloud Shell -> Bash).
# It rebuilds the ScoreVault Function App package and deploys it server-side.
set -euo pipefail

RG="rg-scorevault-cw2"
FUNC="func-scorevault-b01089110"
REPO="Einswen/scorevault-cw2"
BRANCH="main"
BASE="https://raw.githubusercontent.com/${REPO}/${BRANCH}"

WORK="$HOME/svfn"
rm -rf "$WORK"
mkdir -p "$WORK/functions"
cd "$WORK"

curl -fsSL "$BASE/functions/function_app.py" -o functions/function_app.py
curl -fsSL "$BASE/functions/host.json" -o functions/host.json
curl -fsSL "$BASE/functions/requirements.txt" -o functions/requirements.txt

python3 -m pip install --quiet --target functions/.python_packages/lib/site-packages -r functions/requirements.txt

cd functions
zip -q -r ../svfn.zip .
cd "$WORK"

az functionapp config appsettings set -g "$RG" -n "$FUNC" \
  --settings AzureWebJobsFeatureFlags=EnableWorkerIndexing -o none

az functionapp deployment source config-zip -g "$RG" -n "$FUNC" \
  --src svfn.zip --timeout 600 -o none

az functionapp restart -g "$RG" -n "$FUNC" -o none
echo "Done. Wait ~1 minute, then test:"
echo "https://${FUNC}.azurewebsites.net/api/stats"
