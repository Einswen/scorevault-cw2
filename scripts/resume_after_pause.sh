#!/usr/bin/env bash
# Resume ScoreVault after the cost pause (SQL DB deleted, Function App stopped).
set -euo pipefail
cd "$(dirname "$0")/.."
set -a; source .env; set +a
export PATH="$PWD/.venv/bin:$PATH"

echo "1) recreate SQL database (Basic)…"
az sql db create -g "$RG" -s "$SQL_SERVER" -n "$SQL_DB" --service-objective Basic -o none
echo "2) wait for database Online…"
for i in $(seq 1 60); do
  st=$(az sql db show -g "$RG" -s "$SQL_SERVER" -n "$SQL_DB" --query status -o tsv 2>/dev/null || true)
  [ "$st" = "Online" ] && break
  sleep 5
done
echo "3) apply schema…"
.venv-sql/bin/python scripts/apply_schema.py
echo "4) restore rows from JSON backup…"
.venv-sql/bin/python scripts/seed_scores.py sql/backup/scorevault-scores-20261214.json
echo "5) start Function App…"
az functionapp start -g "$RG" -n "$FUNC" -o none
echo "done. Test: curl <RAA_URL> ; curl https://$FUNC.azurewebsites.net/api/stats"
