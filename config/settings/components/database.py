"""
Database-adjacent service settings shared across environments.
"""

from __future__ import annotations

import os
from urllib.parse import urlsplit, urlunsplit


def _redis_url_with_db(redis_url: str, db: int) -> str:
    parsed = urlsplit(redis_url)
    if not parsed.scheme or not parsed.netloc:
        return redis_url

    path_parts = [part for part in parsed.path.split("/") if part]
    if path_parts and path_parts[-1].isdigit():
        path_parts[-1] = str(db)
    else:
        path_parts.append(str(db))

    return urlunsplit(parsed._replace(path="/" + "/".join(path_parts)))


REDIS_URL = os.getenv("REDIS_URL", "redis://127.0.0.1:6379/0").strip()
REDIS_CACHE_URL = _redis_url_with_db(REDIS_URL, 1)
CELERY_BROKER_URL = _redis_url_with_db(REDIS_URL, 2)

CELERY_RESULT_BACKEND = CELERY_BROKER_URL
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"
CELERY_TIMEZONE = "Asia/Baku"
CELERY_TASK_TRACK_STARTED = True
CELERY_TASK_TIME_LIMIT = 300
CELERY_TASK_SOFT_TIME_LIMIT = 240

