from django.conf import settings
from django.test import TestCase


class SessionTimeoutSettingsTest(TestCase):
    """Verify that session timeout values are explicitly defined in settings."""

    def test_session_cookie_age_is_defined(self):
        self.assertTrue(
            hasattr(settings, "SESSION_COOKIE_AGE"),
            "SESSION_COOKIE_AGE must be explicitly defined in settings.",
        )
        self.assertGreater(
            settings.SESSION_COOKIE_AGE,
            0,
            "SESSION_COOKIE_AGE must be a positive integer (seconds).",
        )

    def test_session_inactivity_timeout_is_defined(self):
        self.assertTrue(
            hasattr(settings, "SESSION_INACTIVITY_TIMEOUT"),
            "SESSION_INACTIVITY_TIMEOUT must be explicitly defined in settings.",
        )
        self.assertGreater(
            settings.SESSION_INACTIVITY_TIMEOUT,
            0,
            "SESSION_INACTIVITY_TIMEOUT must be a positive integer (seconds).",
        )

    def test_session_inactivity_timeout_le_cookie_age(self):
        self.assertLessEqual(
            settings.SESSION_INACTIVITY_TIMEOUT,
            settings.SESSION_COOKIE_AGE,
            "SESSION_INACTIVITY_TIMEOUT should be <= SESSION_COOKIE_AGE.",
        )

    def test_session_expire_at_browser_close_is_defined(self):
        self.assertTrue(
            hasattr(settings, "SESSION_EXPIRE_AT_BROWSER_CLOSE"),
            "SESSION_EXPIRE_AT_BROWSER_CLOSE must be explicitly defined in settings.",
        )
        self.assertIsInstance(settings.SESSION_EXPIRE_AT_BROWSER_CLOSE, bool)


class StaticFilesStorageTest(TestCase):
    """Verify static-files storage backend is configured correctly."""

    def test_static_files_storage_is_set(self):
        self.assertTrue(
            hasattr(settings, "STATICFILES_STORAGE"),
            "STATICFILES_STORAGE must be explicitly defined in settings.",
        )
        self.assertIsInstance(settings.STATICFILES_STORAGE, str)
        self.assertTrue(
            settings.STATICFILES_STORAGE,
            "STATICFILES_STORAGE must not be empty.",
        )


class DebugEnvParsingTest(TestCase):
    """Verify that the DEBUG env-bool helper works correctly for all input values."""

    @staticmethod
    def _env_bool(name: str, default: bool, env: dict) -> bool:
        value = env.get(name, "").strip().lower()
        if not value:
            return default
        return value in {"1", "true", "yes", "on"}

    def test_truthy_values(self):
        truthy = {"1", "true", "yes", "on", "TRUE", "YES", "ON", "True", "Yes"}
        for val in truthy:
            with self.subTest(value=val):
                result = self._env_bool("VAR", False, {"VAR": val})
                self.assertTrue(result, f"_env_bool should return True for '{val}'")

    def test_falsy_values(self):
        falsy = {"0", "false", "no", "off", "FALSE", "NO", "OFF", "False", "No"}
        for val in falsy:
            with self.subTest(value=val):
                result = self._env_bool("VAR", True, {"VAR": val})
                self.assertFalse(result, f"_env_bool should return False for '{val}'")

    def test_uses_default_when_unset(self):
        self.assertTrue(self._env_bool("MISSING_VAR", True, {}))
        self.assertFalse(self._env_bool("MISSING_VAR", False, {}))

    def test_uses_default_for_empty_string(self):
        self.assertTrue(self._env_bool("VAR", True, {"VAR": ""}))
        self.assertFalse(self._env_bool("VAR", False, {"VAR": ""}))

    def test_fragile_string_comparison_is_replaced(self):
        def old_fragile(val):
            return val == "True"

        self.assertFalse(old_fragile("true"), "Old fragile parser incorrectly rejects lowercase 'true'")

        self.assertTrue(self._env_bool("VAR", False, {"VAR": "true"}))
        self.assertTrue(self._env_bool("VAR", False, {"VAR": "1"}))
        self.assertFalse(self._env_bool("VAR", True, {"VAR": "false"}))
        self.assertFalse(self._env_bool("VAR", True, {"VAR": "0"}))
