import os

from dotenv import load_dotenv
from cryptography.fernet import Fernet, InvalidToken


load_dotenv()


def get_cipher():
    key = os.getenv("WORLD_TOKEN_ENCRYPTION_KEY")

    if not key:
        raise RuntimeError(
            "WORLD_TOKEN_ENCRYPTION_KEY is not configured."
        )

    try:
        return Fernet(key.encode("ascii"))
    except (ValueError, TypeError):
        raise RuntimeError(
            "WORLD_TOKEN_ENCRYPTION_KEY is invalid."
        )


def encrypt_secret(value):
    if not isinstance(value, str) or not value:
        raise ValueError("Secret must be a non-empty string.")

    return get_cipher().encrypt(
        value.encode("utf-8")
    ).decode("ascii")


def decrypt_secret(encrypted_value):
    if not isinstance(encrypted_value, str) or not encrypted_value:
        raise ValueError("Encrypted secret is required.")

    try:
        return get_cipher().decrypt(
            encrypted_value.encode("ascii")
        ).decode("utf-8")
    except (InvalidToken, UnicodeError, ValueError):
        raise ValueError("Unable to decrypt secret.")
