#!/bin/bash
# Run Free Workspace on http://127.0.0.1:8000
cd "$(dirname "$0")"
if [ ! -d .venv ]; then
  python3 -m venv .venv
  .venv/bin/pip install -r requirements.txt
fi
.venv/bin/python -m uvicorn app.main:app --port 8000 --host 127.0.0.1
