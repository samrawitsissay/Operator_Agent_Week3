
import hashlib
import hmac
import json
import os
import secrets
import time
from pathlib import Path


CREDENTIALS_FILE = Path("data/owner_credentials.json")
ITERATIONS = 600_000
SESSION_DURATION = 15 * 60

# Active sessions exist only in this Python process.
_SESSIONS = {}


def hash_password(password, salt):
    return hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        ITERATIONS,
    )


def create_owner_credentials(password, owner_id):
    if not isinstance(password, str) or len(password) < 12:
        raise ValueError("Password must contain at least 12 characters.")

    if not owner_id:
        raise ValueError("Owner ID is required.")

    salt = os.urandom(16)
    password_hash = hash_password(password, salt)

    CREDENTIALS_FILE.parent.mkdir(parents=True, exist_ok=True)

    credentials = {
        "schema_version": "1.0",
        "owner_id": owner_id,
        "salt": salt.hex(),
        "password_hash": password_hash.hex(),
        "iterations": ITERATIONS,
    }

    temporary_file = CREDENTIALS_FILE.with_suffix(".tmp")

    temporary_file.write_text(
        json.dumps(credentials, indent=2),
        encoding="utf-8",
    )

    temporary_file.replace(CREDENTIALS_FILE)


def authenticate_owner(password):
    if not CREDENTIALS_FILE.exists():
        raise FileNotFoundError(
            "Owner credentials are not configured. Run setup first."
        )

    credentials = json.loads(
        CREDENTIALS_FILE.read_text(encoding="utf-8")
    )

    salt = bytes.fromhex(credentials["salt"])
    stored_hash = bytes.fromhex(credentials["password_hash"])
    iterations = credentials["iterations"]

    if iterations != ITERATIONS:
        raise ValueError("Unsupported password hashing configuration.")

    supplied_hash = hash_password(password, salt)

    if not hmac.compare_digest(supplied_hash, stored_hash):
        raise PermissionError("Incorrect owner password.")

    session_token = secrets.token_urlsafe(32)

    _SESSIONS[session_token] = {
        "owner_id": credentials["owner_id"],
        "expires_at": time.monotonic() + SESSION_DURATION,
    }

    return session_token


def verify_owner_session(session_token):
    session = _SESSIONS.get(session_token)

    if session is None:
        return None

    if time.monotonic() >= session["expires_at"]:
        _SESSIONS.pop(session_token, None)
        return None

    return session["owner_id"]


def revoke_owner_session(session_token):
    _SESSIONS.pop(session_token, None)
