#!/usr/bin/env bash
# Existing resource group only. Re-running never replaces existing rows.
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="$PWD/.venv/bin:$PATH"
rg=rg-scorevault-cw2
server=sql-scorevault-b01089110
mkdir -p .local
chmod 700 .local
present=$(az sql db list -g "$rg" -s "$server" --query "[?name=='scorevault'].name" -o tsv)
if [ -z "$present" ]; then
  echo "Creating the billed Basic database."
  az sql db create -g "$rg" -s "$server" -n scorevault --service-objective Basic -o none
  az sql db show -g "$rg" -s "$server" -n scorevault --query databaseId -o tsv > .local/created-database-id
  test -s .local/created-database-id
fi
.venv-sql/bin/python scripts/sql_session.py restore
az functionapp start -g "$rg" -n func-scorevault-b01089110 -o none
.venv/bin/python scripts/warm_up.py
