import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import jwt

from backend.core.config import Settings
from backend.core.security import (
    JWT_ALGORITHM,
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


TEST_ENVIRONMENT = {
    "DATABASE_URL": "postgresql+asyncpg://test:test@localhost/test",
    "GROQ_API_KEY": "test-groq-key",
    "JWT_SECRET_KEY": "test-jwt-signing-key-that-is-at-least-32-bytes",
    "AUTH_COOKIE_SECURE": "false",
}


class AuthSecurityTests(unittest.TestCase):
    def test_password_hash_verification(self):
        password = "a-long-test-password"
        password_hash = hash_password(password)

        self.assertNotEqual(password_hash, password)
        self.assertTrue(verify_password(password, password_hash))
        self.assertFalse(verify_password("incorrect-password", password_hash))
        self.assertFalse(verify_password(password, "unknown-hash-format"))

    def test_access_token_round_trip_and_expiration(self):
        settings = Settings.from_environment(TEST_ENVIRONMENT)
        with patch("backend.core.security.get_settings", return_value=settings):
            token = create_access_token("user-1")
            claims = decode_access_token(token)

            self.assertEqual(claims["sub"], "user-1")
            expired_token = jwt.encode(
                {
                    "sub": "user-1",
                    "exp": datetime.now(timezone.utc) - timedelta(minutes=1),
                },
                TEST_ENVIRONMENT["JWT_SECRET_KEY"],
                algorithm=JWT_ALGORITHM,
            )
            with self.assertRaises(jwt.ExpiredSignatureError):
                decode_access_token(expired_token)

    def test_access_token_rejects_wrong_signing_key(self):
        settings = Settings.from_environment(TEST_ENVIRONMENT)
        token = jwt.encode(
            {"sub": "user-1", "exp": datetime.now(timezone.utc) + timedelta(minutes=5)},
            "different-test-key-with-at-least-32-bytes",
            algorithm=JWT_ALGORITHM,
        )
        with patch("backend.core.security.get_settings", return_value=settings):
            with self.assertRaises(jwt.InvalidTokenError):
                decode_access_token(token)


if __name__ == "__main__":
    unittest.main()
