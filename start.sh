#!/bin/sh
set -eu
python - <<'PY'
import os,server
if len(server.PASSWORD)<16 or not server.SECRET or not server.VERIFY:
    raise SystemExit('Configura META_APP_SECRET, META_VERIFY_TOKEN e INSIGHT_PASSWORD (min 16).')
if not os.environ.get('INSIGHT_DB'):
    raise SystemExit('Configura INSIGHT_DB en almacenamiento persistente.')
with server.connection(): pass
PY
exec gunicorn app:application --bind "0.0.0.0:${PORT:-8000}" --workers 1 --threads 4 --timeout 30 --access-logfile /dev/null
