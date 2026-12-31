import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from backend.services.auth import (
    DuplicateEmailError,
    InvalidCredentialsError,
    authenticate_user,
    register_user,
)


class AuthServiceTests(unittest.IsolatedAsyncioTestCase):
    async def test_register_normalizes_email_and_hashes_password(self):
        db = object()
        with (
            patch(
                "backend.services.auth.users.get_user_by_email",
                new=AsyncMock(return_value=None),
            ),
            patch(
                "backend.services.auth.hash_password",
                return_value="stored-hash",
            ) as hash_password,
            patch(
                "backend.services.auth.users.create_user",
                new=AsyncMock(),
            ) as create_user,
        ):
            user = await register_user(db, "  User@Example.Test ", "a-long-password")

        self.assertEqual(user.email, "user@example.test")
        self.assertEqual(user.password_hash, "stored-hash")
        hash_password.assert_called_once_with("a-long-password")
        create_user.assert_awaited_once_with(db, user)

    async def test_duplicate_email_is_rejected_before_hashing(self):
        existing = SimpleNamespace(email="user@example.test")
        with (
            patch(
                "backend.services.auth.users.get_user_by_email",
                new=AsyncMock(return_value=existing),
            ),
            patch("backend.services.auth.hash_password") as hash_password,
        ):
            with self.assertRaises(DuplicateEmailError):
                await register_user(object(), "User@example.test", "a-long-password")

        hash_password.assert_not_called()

    async def test_login_uses_generic_failure_for_wrong_password(self):
        user = SimpleNamespace(
            id="user-1",
            email="user@example.test",
            password_hash="stored-hash",
            is_active=True,
        )
        with (
            patch(
                "backend.services.auth.users.get_user_by_email",
                new=AsyncMock(return_value=user),
            ),
            patch(
                "backend.services.auth.verify_password",
                return_value=False,
            ),
        ):
            with self.assertRaises(InvalidCredentialsError):
                await authenticate_user(object(), user.email, "wrong-password")


if __name__ == "__main__":
    unittest.main()
