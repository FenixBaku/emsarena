"""
Logging-related settings helpers shared across environments.
"""

from __future__ import annotations

import os
from copy import deepcopy

from django.contrib.messages import constants as messages

MESSAGE_TAGS = {
    messages.DEBUG: "debug",
    messages.INFO: "info",
    messages.SUCCESS: "success",
    messages.WARNING: "warning",
    messages.ERROR: "danger",
}

_BASE_LOGGING_FILTERS = {
    "mask_sensitive": {
        "()": "core.logging_filters.SensitiveDataFilter",
    },
    "request_id": {
        "()": "core.logging_filters.RequestIdFilter",
    },
}


def build_console_logging(
    *,
    formatter_name: str,
    formatter_config: dict[str, object],
    extra_loggers: dict[str, dict[str, object]] | None = None,
) -> dict[str, object]:
    loggers = {
        "django": {
            "handlers": ["console"],
            "level": os.getenv("DJANGO_LOG_LEVEL", "INFO"),
            "propagate": False,
        },
    }
    if extra_loggers:
        loggers.update(deepcopy(extra_loggers))

    return {
        "version": 1,
        "disable_existing_loggers": False,
        "filters": deepcopy(_BASE_LOGGING_FILTERS),
        "formatters": {
            formatter_name: deepcopy(formatter_config),
        },
        "handlers": {
            "console": {
                "class": "logging.StreamHandler",
                "formatter": formatter_name,
                "filters": ["mask_sensitive", "request_id"],
            },
        },
        "root": {
            "handlers": ["console"],
            "level": "INFO",
        },
        "loggers": loggers,
    }

