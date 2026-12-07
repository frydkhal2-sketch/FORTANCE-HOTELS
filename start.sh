web: python fix_app.py && gunicorn app:app --bind 0.0.0.0:${PORT:-5000}
