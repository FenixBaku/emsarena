"""
Security headers, cookies, admin hardening, and CSP settings.
"""

from __future__ import annotations

import os

from csp.constants import NONCE, NONE, SELF, UNSAFE_INLINE

from . import split_csv_env

ADMIN_URL_PREFIX = os.getenv("ADMIN_URL_PREFIX", "admin/")
ADMIN_ALLOWED_IPS = split_csv_env("ADMIN_ALLOWED_IPS")
ADMIN_LOGIN_RATE_LIMIT = os.getenv("ADMIN_LOGIN_RATE_LIMIT", "5/5m")
ADMIN_2FA_REQUIRED = os.getenv("ADMIN_2FA_REQUIRED", "False").strip().lower() in {"1", "true", "yes", "on"}
ADMIN_OTP_VERIFY_RATE_LIMIT = os.getenv("ADMIN_OTP_VERIFY_RATE_LIMIT", "5/10m")
ADMIN_OTP_RESEND_RATE_LIMIT = os.getenv("ADMIN_OTP_RESEND_RATE_LIMIT", "3/10m")

SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_HTTPONLY = False
CSRF_COOKIE_SAMESITE = "Lax"
LANGUAGE_COOKIE_HTTPONLY = True
LANGUAGE_COOKIE_SAMESITE = "Lax"

SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"

CONTENT_SECURITY_POLICY = {
    "DIRECTIVES": {
        "default-src": [SELF],
        "font-src": [
            SELF,
            "data:",
            "https://fonts.gstatic.com",
        ],
        "img-src": [
            SELF,
            "data:",
            "blob:",
        ],
        "media-src": [
            SELF,
            "blob:",
        ],
        "script-src": [
            SELF,
            NONCE,
        ],
        "style-src": [
            SELF,
            NONCE,
            "https://fonts.googleapis.com",
        ],
        "style-src-attr": [
            UNSAFE_INLINE,
        ],
        "connect-src": [
            SELF,
            "ws://127.0.0.1:8000",
            "ws://localhost:8000",
            "ws://0.0.0.0:8000",
        ],
        "object-src": [NONE],
        "base-uri": [SELF],
        "frame-ancestors": [NONE],
        "form-action": [SELF],
    }
}

