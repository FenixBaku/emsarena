from django.test import TestCase
from django.urls import reverse

from tests.security._helpers import csrf_client_with_pending_email, parse_csp


class AuthSecurityConfigurationTest(TestCase):
    def test_verify_code_csrf_failures_still_include_csp(self):
        client = csrf_client_with_pending_email()

        response = client.post(reverse("accounts:verify_code"), {"code": "123456"})

        self.assertEqual(response.status_code, 403)
        directives = parse_csp(response)
        self.assertIn("style-src", directives)
        self.assertNotIn("'unsafe-inline'", directives["style-src"])

    def test_resend_code_csrf_failures_still_include_csp(self):
        client = csrf_client_with_pending_email()

        response = client.post(reverse("accounts:resend_code"))

        self.assertEqual(response.status_code, 403)
        directives = parse_csp(response)
        self.assertIn("style-src", directives)
        self.assertNotIn("'unsafe-inline'", directives["style-src"])
