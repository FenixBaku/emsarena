#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

RECREATE_DB=0
for arg in "$@"; do
  if [[ "$arg" == "--create-db" ]]; then
    RECREATE_DB=1
    break
  fi
done
export EMSARENA_RECREATE_TEST_DB="$RECREATE_DB"

if [[ ! -f .env ]]; then
  cat >&2 <<'EOF'
Missing .env in the project root.

Create .env with at least:
  SECRET_KEY=...
  DATABASE_URL=postgresql://<user>:<password>@localhost:5432/<database>
EOF
  exit 1
fi

python - <<'PY'
import os
import sys
from pathlib import Path

import dj_database_url
import psycopg2
from psycopg2 import sql
from dotenv import load_dotenv

env_path = Path(".env")
load_dotenv(env_path)

database_url = (os.getenv("DATABASE_URL") or "").strip()
recreate_test_db = os.getenv("EMSARENA_RECREATE_TEST_DB") == "1"
if not database_url:
    print("DATABASE_URL is missing from your environment/.env. Tests require PostgreSQL.", file=sys.stderr)
    sys.exit(1)

config = dj_database_url.parse(database_url)
engine = config.get("ENGINE") or "<unknown>"
host = config.get("HOST") or "localhost"
name = config.get("NAME") or "<unknown>"
test_name = f"test_{name}"

print(f"[db-check] active DB engine: {engine}")
print(f"[db-check] DB host: {host}")
print(f"[db-check] DB name: {name}")
print(f"[db-check] Django test DB name: {test_name}")

if engine != "django.db.backends.postgresql":
    print(
        "Tests must run against PostgreSQL. DATABASE_URL resolved to "
        f"{engine!r}.",
        file=sys.stderr,
    )
    sys.exit(1)

try:
    conn = psycopg2.connect(database_url)
except Exception as exc:
    print(f"PostgreSQL is not reachable with DATABASE_URL: {exc}", file=sys.stderr)
    sys.exit(1)

conn.autocommit = True
try:
    with conn.cursor() as cursor:
        if recreate_test_db:
            cursor.execute("select 1 from pg_database where datname = %s", (test_name,))
            if cursor.fetchone():
                print(f"[db-check] --create-db requested; dropping existing test DB: {test_name}")
                cursor.execute(
                    """
                    select pg_terminate_backend(pid)
                    from pg_stat_activity
                    where datname = %s and pid <> pg_backend_pid()
                    """,
                    (test_name,),
                )
                cursor.execute(sql.SQL("drop database if exists {}").format(sql.Identifier(test_name)))
        cursor.execute("select current_database(), inet_server_addr()::text, inet_server_port()")
        db_name, server_addr, server_port = cursor.fetchone()
        print(f"[db-check] PostgreSQL connection OK: {db_name} @ {server_addr}:{server_port}")
finally:
    conn.close()
PY

python - <<'PY'
import os
import sys

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.test")

import django

django.setup()

from django.conf import settings
from django.db import connection

db = settings.DATABASES["default"]
engine = db.get("ENGINE") or "<unknown>"
host = db.get("HOST") or "localhost"
name = db.get("NAME") or "<unknown>"
test_name = connection.creation._get_test_db_name()

print(f"[django-test] active DB engine: {engine}")
print(f"[django-test] DB host: {host}")
print(f"[django-test] DB name: {name}")
print(f"[django-test] Django test DB name: {test_name}")

if connection.vendor != "postgresql":
    print("config.settings.test did not resolve to PostgreSQL.", file=sys.stderr)
    sys.exit(1)
PY

pytest --reuse-db apps/notifications/tests "$@"
