#!/usr/bin/env bash
# Explicitly invoked for a temporary recording session only.
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="$PWD/.venv/bin:$PATH"
rg=rg-scorevault-cw2
server=sql-scorevault-b01089110
test "${1:-}" = '--backup-and-remove-session-db' || { echo 'Pass --backup-and-remove-session-db to confirm.'; exit 1; }
id=$(az sql db show -g "$rg" -s "$server" -n scorevault --query databaseId -o tsv)
test -n "$id" && test "$id" = "$(cat .local/created-database-id)" || { echo 'Database identity mismatch. Stopping.'; exit 1; }
az functionapp stop -g "$rg" -n func-scorevault-b01089110 -o none
.venv-sql/bin/python scripts/sql_session.py backup
az sql db delete -g "$rg" -s "$server" -n scorevault --yes -o none
az sql db list -g "$rg" -s "$server" --query '[].name' -o table
az functionapp show -g "$rg" -n func-scorevault-b01089110 --query state -o tsv
