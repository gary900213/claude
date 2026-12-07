#!/usr/bin/env bash
# Daily refresh: fetch the three strategy sites + TW patch notes, rebuild ../index.html and ../icons.webp.
set -euo pipefail
cd "$(dirname "$0")"
rm -f .cache/*.json .cache/*.txt .cache/*.html .cache/*.js   # keep .cache/icons as a download cache
node fetch.js .cache
python3 -I build.py .cache
