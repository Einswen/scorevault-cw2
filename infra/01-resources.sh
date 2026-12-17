#!/usr/bin/env bash
# Historical first-time infrastructure bootstrap only. Existing deployments use scripts/resume_after_pause.sh.
# Usage: ./01-resources.sh
set -euo pipefail
cd "$(dirname "$0")/.."
if [ -f .env ] || az group exists --name rg-scorevault-cw2 --output tsv | grep -qx true; then
  echo "This project is already configured. Use scripts/resume_after_pause.sh." >&2
  exit 1
fi

RG="rg-scorevault-cw2"
LOC="denmarkeast"
ST="stscorevaultb01089110"
SQL_SERVER="sql-scorevault-b01089110"
SQL_DB="scorevault"
SQL_ADMIN="svadmin"
FUNC="func-scorevault-b01089110"
COG="cog-translator-scorevault"

echo "== Resource group =="
az group create -n "$RG" -l "$LOC" -o none

echo "== Storage account (blob + static website) =="
az storage account create -g "$RG" -n "$ST" -l "$LOC" --sku Standard_LRS --kind StorageV2 \
  --allow-blob-public-access false --min-tls-version TLS1_2 -o none
az storage container create --account-name "$ST" -n scores --auth-mode key -o none
az storage container create --account-name "$ST" -n videos --auth-mode key -o none
az storage blob service-properties update --account-name "$ST" --static-website \
  --404-document 404.html --index-document index.html --auth-mode key -o none

echo "== Azure SQL server + database =="
SQL_PASSWORD="${SQL_PASSWORD:-$(openssl rand -base64 24 | tr -d '/+=' | cut -c1-24)}"
if ! az sql server show -g "$RG" -n "$SQL_SERVER" -o none 2>/dev/null; then
  az sql server create -g "$RG" -n "$SQL_SERVER" -l "$LOC" \
    -u "$SQL_ADMIN" -p "$SQL_PASSWORD" -o none
fi
az sql db create -g "$RG" -s "$SQL_SERVER" -n "$SQL_DB" --service-objective Basic -o none

echo "== Firewall: allow Azure services + this machine =="
az sql server firewall-rule create -g "$RG" -s "$SQL_SERVER" \
  -n AllowAzureServices --start-ip-address 0.0.0.0 --end-ip-address 0.0.0.0 -o none
CLIENT_IP="$(curl -s -m 10 https://api.ipify.org || true)"
if [ -n "$CLIENT_IP" ]; then
  az sql server firewall-rule create -g "$RG" -s "$SQL_SERVER" \
    -n AllowClientIP --start-ip-address "$CLIENT_IP" --end-ip-address "$CLIENT_IP" -o none
  echo "Client firewall rule added for $CLIENT_IP"
fi

echo "== Translator (advanced feature #2) =="
if ! az cognitiveservices account show -g "$RG" -n "$COG" -o none 2>/dev/null; then
  az cognitiveservices account create -g "$RG" -n "$COG" -l "$LOC" \
    --kind TextTranslation --sku F0 --yes -o none
fi

echo "== Function App (advanced feature #1) =="
if ! az functionapp show -g "$RG" -n "$FUNC" -o none 2>/dev/null; then
  az functionapp create -g "$RG" -n "$FUNC" --storage-account "$ST" \
    --consumption-plan-location "$LOC" --runtime python --runtime-version 3.11 \
    --functions-version 4 --os-type Linux -o none
fi

cat > .env <<EOF
RG=$RG
LOC=$LOC
ST=$ST
SQL_SERVER=$SQL_SERVER
SQL_DB=$SQL_DB
SQL_ADMIN=$SQL_ADMIN
SQL_PASSWORD=$SQL_PASSWORD
FUNC=$FUNC
COG=$COG
EOF
chmod 600 .env
echo "Resources created. Credentials saved to .env (gitignored)."
