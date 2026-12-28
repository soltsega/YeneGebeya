
import pytest

from app.modules.users.security import (
    hash_password,
    validate_password,
    verify_password,
)


@pytest.mark.parametrize(
    "password",
    [
        "abc123",       # Too short
        "abcdefgh",    # No number
        "12345678",    # No letter
        "abcdefgh" + "1" * 57,  # More than 64 characters
    ],
)
def test_rejects_weak_passwords(password):
    with pytest.raises(ValueError):
        validate_password(password)


@pytest.mark.parametrize(
    "password",
    [
        "Abc12345",
        "abcdefgh123",
        "1234567a",
        "A" * 63 + "1",
    ],
)
def test_accepts_valid_passwords(password):
    validate_password(password)


def test_hash_password_does_not_store_plaintext():
    password = "SecurePass123"
    password_hash = hash_password(password)

    assert password_hash != password


def test_hash_password_generates_different_hashes():
    password = "SecurePass123"

    hash1 = hash_password(password)
    hash2 = hash_password(password)

    assert hash1 != hash2


def test_verify_password_accepts_correct_password():
    password = "SecurePass123"
    password_hash = hash_password(password)

    assert verify_password(password, password_hash) is True


def test_verify_password_rejects_incorrect_password():
    password_hash = hash_password("SecurePass123")

    assert verify_password("WrongPassword123", password_hash) is False


def test_verify_password_rejects_malformed_hash():
    assert verify_password("SecurePass123", "not-a-valid-hash") is False
