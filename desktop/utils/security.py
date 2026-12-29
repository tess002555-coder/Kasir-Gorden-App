import hashlib
import hmac
import os
import re

PBKDF2_PREFIX = "pbkdf2_sha256$"
PBKDF2_ITERATIONS = 100_000
_SHA256_HEX_RE = re.compile(r"^[0-9a-f]{64}$")


def hash_password(password: str) -> str:
    """Membuat hash password PBKDF2-HMAC-SHA256 dengan salt acak 16 byte."""
    salt = os.urandom(16)
    dk = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        PBKDF2_ITERATIONS,
    )
    return f"{PBKDF2_PREFIX}{PBKDF2_ITERATIONS}${salt.hex()}${dk.hex()}"


def is_pbkdf2_hash(stored: str) -> bool:
    """Mengembalikan True jika string sudah berformat PBKDF2-HMAC-SHA256."""
    return bool(stored and str(stored).startswith(PBKDF2_PREFIX))


def is_hashed_password(stored: str) -> bool:
    """Mengembalikan True jika string berupa hash PBKDF2 atau SHA-256 legacy."""
    if not stored:
        return False
    text = str(stored)
    return is_pbkdf2_hash(text) or bool(_SHA256_HEX_RE.fullmatch(text))


def verify_password(stored_password_hash: str, provided_password: str) -> bool:
    """Memverifikasi password terhadap hash PBKDF2 atau SHA-256 legacy."""
    if not stored_password_hash or provided_password is None:
        return False
    stored = str(stored_password_hash)

    if is_pbkdf2_hash(stored):
        parts = stored.split("$")
        if len(parts) != 4:
            return False
        _, iter_str, salt_hex, expected_hex = parts
        try:
            iterations = int(iter_str)
            salt = bytes.fromhex(salt_hex)
        except ValueError:
            return False
        dk = hashlib.pbkdf2_hmac(
            "sha256",
            provided_password.encode("utf-8"),
            salt,
            iterations,
        )
        return hmac.compare_digest(dk.hex(), expected_hex)

    # Kompatibilitas hash SHA-256 legacy (64 karakter hex)
    legacy_hash = hashlib.sha256(provided_password.encode("utf-8")).hexdigest()
    return hmac.compare_digest(stored, legacy_hash)
