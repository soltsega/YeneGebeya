
"""Password validation and secure password hashing."""

import bcrypt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

# Argon2id is the default algorithm used by PasswordHasher.
# Its default parameters include a random salt for each password.
password_hasher = PasswordHasher()


def validate_password(password: str) -> None:
    """Validate the password against the registration requirements.

    Raises:
        ValueError: If the password does not meet the requirements.
    """
    if len(password) < 8:
        raise ValueError("Password must contain at least 8 characters.")

    if len(password) > 64:
        raise ValueError("Password must not exceed 64 characters.")

    if not any(char.isalpha() for char in password):
        raise ValueError("Password must contain at least one letter.")

    if not any(char.isdigit() for char in password):
        raise ValueError("Password must contain at least one number.")


def hash_password(password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    return password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a plaintext password against its stored hash.

    Supports both Argon2id and legacy bcrypt hashes.
    """
    if password_hash.startswith("$2"):
        try:
            return bcrypt.checkpw(
                password.encode("utf-8"), password_hash.encode("utf-8")
            )
        except ValueError:
            return False
    try:
        return password_hasher.verify(password_hash, password)
    except (InvalidHashError, VerificationError):
        return False
