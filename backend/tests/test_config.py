import os
import unittest
from unittest.mock import patch

from pydantic import SecretStr

from backend.core.config import (
    DEFAULT_CORS_ORIGINS,
    DEFAULT_GROQ_MODEL,
    DEFAULT_LOG_LEVEL,
    DEFAULT_RAG_TOP_K,
    ConfigurationError,
    Settings,
    get_settings,
)


VALID_ENVIRONMENT = {
    "DATABASE_URL": (
        "postgresql+asyncpg://test_user:test_password@localhost:5432/test_db"
    ),
    "GROQ_API_KEY": "test-groq-key",
    "JWT_SECRET_KEY": "test-jwt-signing-key-that-is-at-least-32-bytes",
    "AUTH_COOKIE_SECURE": "false",
}


class SettingsTests(unittest.TestCase):
    def setUp(self):
        get_settings.cache_clear()

    def tearDown(self):
        get_settings.cache_clear()

    def test_requires_database_url(self):
        with self.assertRaisesRegex(ConfigurationError, "DATABASE_URL is required"):
            Settings.from_environment({})

    def test_requires_groq_api_key(self):
        environment = {"DATABASE_URL": VALID_ENVIRONMENT["DATABASE_URL"]}

        with self.assertRaisesRegex(ConfigurationError, "GROQ_API_KEY is required"):
            Settings.from_environment(environment)

    def test_requires_a_strong_jwt_secret(self):
        for value in ("", "too-short"):
            with self.subTest(value=value):
                environment = {
                    **VALID_ENVIRONMENT,
                    "JWT_SECRET_KEY": value,
                }
                with self.assertRaisesRegex(ConfigurationError, "JWT_SECRET_KEY"):
                    Settings.from_environment(environment)

    def test_requires_explicit_cookie_security_setting(self):
        environment = dict(VALID_ENVIRONMENT)
        environment.pop("AUTH_COOKIE_SECURE")

        with self.assertRaisesRegex(ConfigurationError, "AUTH_COOKIE_SECURE"):
            Settings.from_environment(environment)

    def test_rejects_malformed_or_unsupported_database_urls(self):
        for value in ("not-a-url", "postgresql://localhost/test_db"):
            with self.subTest(value=value):
                environment = {
                    **VALID_ENVIRONMENT,
                    "DATABASE_URL": value,
                }
                with self.assertRaisesRegex(ConfigurationError, "DATABASE_URL"):
                    Settings.from_environment(environment)

    def test_accepts_valid_configuration(self):
        settings = Settings.from_environment({
            **VALID_ENVIRONMENT,
            "GROQ_MODEL": "test-model",
            "RAG_TOP_K": "8",
            "LOG_LEVEL": "debug",
            "CORS_ORIGINS": "http://localhost:5173, https://example.test",
            "AUTH_COOKIE_SECURE": "true",
        })

        self.assertEqual(settings.groq_model, "test-model")
        self.assertEqual(settings.groq_api_key.get_secret_value(), "test-groq-key")
        self.assertEqual(settings.rag_top_k, 8)
        self.assertEqual(settings.log_level, "DEBUG")
        self.assertEqual(settings.jwt_access_token_minutes, 15)
        self.assertTrue(settings.auth_cookie_secure)
        self.assertEqual(
            settings.cors_origins,
            ("http://localhost:5173", "https://example.test"),
        )

    def test_invalid_rag_top_k_is_rejected(self):
        for value in ("not-a-number", "0", "21"):
            with self.subTest(value=value):
                environment = {**VALID_ENVIRONMENT, "RAG_TOP_K": value}
                with self.assertRaisesRegex(ConfigurationError, "RAG_TOP_K"):
                    Settings.from_environment(environment)

    def test_optional_settings_have_defaults(self):
        settings = Settings.from_environment(VALID_ENVIRONMENT)

        self.assertEqual(settings.groq_model, DEFAULT_GROQ_MODEL)
        self.assertEqual(settings.rag_top_k, DEFAULT_RAG_TOP_K)
        self.assertEqual(settings.log_level, DEFAULT_LOG_LEVEL)
        self.assertEqual(settings.cors_origins, DEFAULT_CORS_ORIGINS)
        self.assertEqual(settings.jwt_access_token_minutes, 15)

    def test_validates_auth_cookie_and_token_lifetime_settings(self):
        settings = Settings.from_environment({
            **VALID_ENVIRONMENT,
            "JWT_ACCESS_TOKEN_MINUTES": "30",
            "AUTH_COOKIE_SECURE": "true",
        })
        self.assertEqual(settings.jwt_access_token_minutes, 30)
        self.assertTrue(settings.auth_cookie_secure)

        with self.assertRaisesRegex(ConfigurationError, "AUTH_COOKIE_SECURE"):
            Settings.from_environment({
                **VALID_ENVIRONMENT,
                "CORS_ORIGINS": "https://app.example.test",
            })

        for name, value in (
            ("JWT_ACCESS_TOKEN_MINUTES", "not-a-number"),
            ("JWT_ACCESS_TOKEN_MINUTES", "0"),
            ("JWT_ACCESS_TOKEN_MINUTES", "1441"),
            ("AUTH_COOKIE_SECURE", "yes"),
        ):
            with self.subTest(name=name, value=value):
                with self.assertRaisesRegex(ConfigurationError, name):
                    Settings.from_environment({
                        **VALID_ENVIRONMENT,
                        name: value,
                    })

    def test_secrets_are_masked_in_representations(self):
        settings = Settings.from_environment(VALID_ENVIRONMENT)
        settings_repr = repr(settings)

        self.assertIsInstance(settings.database_url, SecretStr)
        self.assertIsInstance(settings.groq_api_key, SecretStr)
        self.assertIsInstance(settings.jwt_secret_key, SecretStr)
        self.assertNotIn("test_password", settings_repr)
        self.assertNotIn("test-groq-key", settings_repr)
        self.assertNotIn(
            VALID_ENVIRONMENT["JWT_SECRET_KEY"],
            settings_repr,
        )
        self.assertNotIn("test_password", str(settings.database_url))
        self.assertNotIn("test-groq-key", str(settings.groq_api_key))

    def test_get_settings_is_cached_and_reads_environment(self):
        with patch("backend.core.config.load_dotenv") as load_dotenv:
            with patch.dict(os.environ, VALID_ENVIRONMENT, clear=True):
                first = get_settings()
                second = get_settings()

        self.assertIs(first, second)
        load_dotenv.assert_called_once_with()

    def test_rejects_invalid_log_level_and_cors_origin(self):
        with self.assertRaisesRegex(ConfigurationError, "LOG_LEVEL"):
            Settings.from_environment({
                **VALID_ENVIRONMENT,
                "LOG_LEVEL": "TRACE",
            })

        for value in (
            "file:///tmp",
            "https://example.test/path",
            "https://user:pass@example.test",
            "https://example.test:invalid",
        ):
            with self.subTest(origin=value):
                with self.assertRaisesRegex(ConfigurationError, "CORS_ORIGINS"):
                    Settings.from_environment({
                        **VALID_ENVIRONMENT,
                        "CORS_ORIGINS": value,
                    })


if __name__ == "__main__":
    unittest.main()
