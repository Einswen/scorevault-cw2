#!/usr/bin/env bash
# Accept one job. Only the reviewed checkout may publish from this session.
set -euo pipefail
cd "$(dirname "$0")/.."
test "$(git remote get-url origin)" = "https://github.com/Einswen/scorevault-cw2.git"
test "$(git branch --show-current)" = "main"
git diff --quiet HEAD -- frontend pipeline scripts functions infra sql tests
export SV_RELEASE_SHA="$(git rev-parse HEAD)"
export SV_PYTHON="$PWD/.venv/bin/python"
export SV_PACKAGES="$PWD/functions/.python_packages/lib/site-packages"
export PATH="$PWD/.venv/bin:$PATH"
export VSO_AGENT_IGNORE="SV_PYTHON,SV_PACKAGES,SV_RELEASE_SHA,OPENAI_API_KEY,CODEX_OPENAI_API_KEY,AZURE_DEVOPS_EXT_PAT,GH_TOKEN,GITHUB_TOKEN"
cd .agent
exec ./run.sh --once
