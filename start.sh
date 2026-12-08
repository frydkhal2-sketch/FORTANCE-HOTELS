#!/bin/sh
set -eu

python fix_app.py
exec gunicorn app:app --bind "0.0.0.0:${PORT:-5000}"
