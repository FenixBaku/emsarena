"""
Shared helpers for security-focused tests.
"""

from django.contrib.auth import get_user_model
from django.test import Client

User = get_user_model()


def parse_csp(response):
    directives = {}
    for chunk in response.headers["Content-Security-Policy"].split(";"):
        chunk = chunk.strip()
        if not chunk:
            continue
        name, _, value = chunk.partition(" ")
        directives[name] = value
    return directives


def csrf_client_with_pending_email():
    client = Client(enforce_csrf_checks=True)
    user = User.objects.create_user(
        username="otpsecurityuser",
        email="otpsecurity@example.com",
        password="StrongPass123!",
        is_active=False,
    )
    session = client.session
    session["pending_verify_email"] = user.email
    session.save()
    return client
