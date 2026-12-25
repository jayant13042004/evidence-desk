#!/bin/sh
set -eu
npm ci --prefix frontend --include=dev
VITE_CLOUD=true npm run build --prefix frontend
pip install -r requirements.txt
HF_HUB_DISABLE_XET=1 python -m backend.app.compact
cp -r demo frontend/dist/benchmark
