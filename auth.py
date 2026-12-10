"""Password hashing, security-question recovery, and access-code helpers."""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets

DEFAULT_MANAGER_ACCESS_CODE = "CARE-MGR-2026"
PBKDF2_ITERATIONS = 120_000

SECURITY_QUESTIONS = [
    "What city were you born in?",
    "What was the name of your first pet?",
    "What is the name of the street you grew up on?",
    "What was the make of your first car?",
    "What is your mother's maiden name?",
]


def hash_secret(secret: str, *, salt: str | None = None) -> tuple[str, str]:
    """Hash a password or security answer using PBKDF2-HMAC-SHA256."""
    actual_salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        secret.encode("utf-8"),
        actual_salt.encode("utf-8"),
        PBKDF2_ITERATIONS,
    ).hex()
    return digest, actual_salt


def verify_secret(secret: str, expected_hash: str, salt: str) -> bool:
    """Verify a secret against a stored PBKDF2 hash in constant time."""
    actual_hash, _ = hash_secret(secret, salt=salt)
    return hmac.compare_digest(actual_hash, expected_hash)


def normalize_security_answer(answer: str) -> str:
    """Normalize a security answer so minor casing/spacing differences still match."""
    cleaned = " ".join(answer.strip().lower().split())
    if not cleaned:
        raise ValueError("Security answer cannot be empty.")
    return cleaned


def validate_password(password: str) -> str:
    """Validate password strength rules."""
    if len(password) < 6:
        raise ValueError("Password must be at least 6 characters long.")
    return password


def validate_username(username: str) -> str:
    """Validate and normalize a username."""
    cleaned = username.strip()
    if len(cleaned) < 3 or " " in cleaned:
        raise ValueError("Username must be at least 3 characters and contain no spaces.")
    return cleaned


def get_env_manager_code_override() -> str | None:
    """Return an optional environment-variable override for the manager invite code."""
    override = os.environ.get("CARE_MANAGER_CODE", "").strip()
    return override or None
