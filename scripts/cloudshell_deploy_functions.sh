#!/usr/bin/env bash
# From the project checkout on the Mac with its existing Azure CLI and ignored local key.
set -euo pipefail
cd "$(dirname "$0")/.."
UV_CACHE_DIR="$PWD/.uv-cache" .tools/uv pip install --python .venv/bin/python \
  --target .local/build/.python_packages/lib/site-packages --python-platform x86_64-manylinux2014 \
  --only-binary :all: -r functions/requirements.txt
.venv/bin/python scripts/publish_functions.py --apply
