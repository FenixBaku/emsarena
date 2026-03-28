from django.test import TestCase
from django.urls import reverse

from tests.security._helpers import parse_csp


class ContentSecurityPolicyHeaderTest(TestCase):
    def test_subscribe_page_uses_strict_style_src(self):
        response = self.client.get(reverse("subscribe"))

        self.assertEqual(response.status_code, 200)
        directives = parse_csp(response)
        self.assertIn("style-src", directives)
        self.assertNotIn("'unsafe-inline'", directives["style-src"])
        self.assertEqual(directives.get("style-src-attr"), "'unsafe-inline'")
