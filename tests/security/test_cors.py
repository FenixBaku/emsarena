from django.conf import settings
from django.test import TestCase


class StaticCorsConfigurationTest(TestCase):
    def test_whitenoise_disables_wildcard_static_cors(self):
        self.assertFalse(settings.WHITENOISE_ALLOW_ALL_ORIGINS)

        response = self.client.get("/static/css/main.css")

        self.assertEqual(response.status_code, 200)
        self.assertNotEqual(response.headers.get("Access-Control-Allow-Origin"), "*")
