#!/bin/sh
set -eu

python -m compileall -q app.py fix_app.py database_migrations.py sitecustomize.py
exec gunicorn app:app --bind "0.0.0.0:${PORT:-5000}"
