import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from backend.api.v1 import dependencies
from backend.api.v1.endpoints import auth
from backend.core.security import ACCESS_TOKEN_COOKIE
from backend.db.session import get_db
from backend.main import app
from backend.services.auth import DuplicateEmailError, InvalidCredentialsError


class AuthAPITests(unittest.TestCase):
    def setUp(self):
        async def override_get_db():
            yield object()

        app.dependency_overrides[get_db] = override_get_db
        self.client = TestClient(
            app,
            headers={"Origin": "http://localhost:5173"},
        )

    def tearDown(self):
        app.dependency_overrides.pop(get_db, None)

    def test_login_sets_http_only_cookie_without_returning_token(self):
        user = SimpleNamespace(id="user-1", email="user@example.com")
        with (
            patch.object(
                auth,
                "authenticate_user",
                new=AsyncMock(return_value=user),
            ),
            patch.object(auth, "create_access_token", return_value="signed-token"),
        ):
            response = self.client.post(
                "/api/v1/auth/login",
                json={
                    "email": "user@example.com",
                    "password": "valid-password",
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {"user": {"id": "user-1", "email": "user@example.com"}},
        )
        self.assertNotIn("signed-token", response.text)
        cookie = response.headers["set-cookie"]
        self.assertIn("HttpOnly", cookie)
        self.assertIn("SameSite=lax", cookie)
        self.assertIn("nexgoai_access_token=signed-token", cookie)

    def test_login_returns_generic_error_for_invalid_credentials(self):
        with patch.object(
            auth,
            "authenticate_user",
            new=AsyncMock(side_effect=InvalidCredentialsError),
        ):
            response = self.client.post(
                "/api/v1/auth/login",
                json={
                    "email": "missing@example.com",
                    "password": "some-password",
                },
            )

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["detail"], "Invalid email or password.")
        self.assertNotIn("set-cookie", response.headers)

    def test_registration_creates_account_and_sets_session_cookie(self):
        user = SimpleNamespace(
            id="user-2",
            email="new@example.com",
            password_hash="never-return-this",
        )
        with (
            patch.object(
                auth,
                "register_user",
                new=AsyncMock(return_value=user),
            ),
            patch.object(auth, "create_access_token", return_value="signed-token"),
        ):
            response = self.client.post(
                "/api/v1/auth/register",
                json={
                    "email": "new@example.com",
                    "password": "a-long-password",
                },
            )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(
            response.json(),
            {"user": {"id": "user-2", "email": "new@example.com"}},
        )
        self.assertNotIn("never-return-this", response.text)
        self.assertIn("HttpOnly", response.headers["set-cookie"])

    def test_registration_duplicate_email_returns_conflict(self):
        with patch.object(
            auth,
            "register_user",
            new=AsyncMock(side_effect=DuplicateEmailError),
        ):
            response = self.client.post(
                "/api/v1/auth/register",
                json={
                    "email": "existing@example.com",
                    "password": "a-long-password",
                },
            )

        self.assertEqual(response.status_code, 409)

    def test_current_user_reads_and_validates_cookie(self):
        user = SimpleNamespace(
            id="user-1",
            email="user@example.com",
            is_active=True,
        )
        with (
            patch.object(
                dependencies,
                "decode_access_token",
                return_value={"sub": "user-1"},
            ),
            patch.object(
                dependencies.users,
                "get_user_by_id",
                new=AsyncMock(return_value=user),
            ),
        ):
            self.client.cookies.set(ACCESS_TOKEN_COOKIE, "signed-token")
            response = self.client.get("/api/v1/auth/me")
            self.client.cookies.delete(ACCESS_TOKEN_COOKIE)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {"id": "user-1", "email": "user@example.com"},
        )

    def test_logout_clears_the_access_cookie(self):
        response = self.client.post("/api/v1/auth/logout")

        self.assertEqual(response.status_code, 204)
        self.assertIn("Max-Age=0", response.headers["set-cookie"])


if __name__ == "__main__":
    unittest.main()
