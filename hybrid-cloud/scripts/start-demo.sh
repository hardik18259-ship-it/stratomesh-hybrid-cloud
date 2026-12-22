#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
HC_MODE=demo HC_DB=data/demo.sqlite3 .venv/bin/python -m uvicorn portal.app:app --host 127.0.0.1 --port 8000
