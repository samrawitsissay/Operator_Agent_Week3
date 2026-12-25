import json
import uuid
from datetime import datetime, timezone

from app.policy.approvals import get_connection


def initialize_session_store():
    with get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS operator_sessions (
                run_id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL UNIQUE,
                owner_id TEXT NOT NULL,
                client_name TEXT NOT NULL,
                status TEXT NOT NULL,
                request_json TEXT NOT NULL,
                response_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)

        columns = {
            row["name"]
            for row in conn.execute(
                "PRAGMA table_info(operator_sessions)"
            ).fetchall()
        }

        if "world_token_encrypted" not in columns:
            conn.execute("""
                ALTER TABLE operator_sessions
                ADD COLUMN world_token_encrypted TEXT
            """)

        conn.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS
            one_active_session_per_owner
            ON operator_sessions(owner_id)
            WHERE status = 'active'
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS stop_requests (
                stop_id TEXT PRIMARY KEY,
                run_id TEXT NOT NULL,
                response_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)


def create_session(run_id, owner_id, client_name, request_data, world_token=None):
    if not isinstance(run_id, str) or not run_id.strip():
        raise ValueError("Run ID is required.")

    if not isinstance(owner_id, str) or not owner_id.strip():
        raise ValueError("Owner ID is required.")

    if not isinstance(client_name, str) or not client_name.strip():
        raise ValueError("Client name is required.")

    if not isinstance(request_data, dict):
        raise ValueError("Session request must be a dictionary.")

    if "operator_token" in request_data:
        raise ValueError(
            "World token must be provided separately, not in request_data."
        )

    encrypted_token = None

    if world_token is not None:
        from app.policy.secrets import encrypt_secret

        encrypted_token = encrypt_secret(world_token)

    now = datetime.now(timezone.utc).isoformat()
    request_json = json.dumps(request_data, sort_keys=True)

    with get_connection() as conn:
        conn.execute("BEGIN IMMEDIATE")

        existing = conn.execute("""
            SELECT response_json
            FROM operator_sessions
            WHERE run_id = ?
        """, (run_id,)).fetchone()

        if existing:
            return json.loads(existing["response_json"])

        active = conn.execute("""
            SELECT run_id
            FROM operator_sessions
            WHERE owner_id = ?
              AND status = 'active'
        """, (owner_id,)).fetchone()

        session_id = str(uuid.uuid4())

        if active:
            response = {
                "accepted": False,
                "message": (
                    "This owner already has an active operator session."
                ),
            }
            status = "rejected"
        else:
            response = {
                "accepted": True,
                "session_id": session_id,
                "message": "Operator session accepted.",
            }
            status = "active"

        conn.execute("""
            INSERT INTO operator_sessions (
                run_id, session_id, owner_id, client_name,
                status, request_json, response_json,
                created_at, updated_at, world_token_encrypted
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            run_id,
            session_id,
            owner_id,
            client_name,
            status,
            request_json,
            json.dumps(response, sort_keys=True),
            now,
            now,
            encrypted_token if status == "active" else None,
        ))

        return response


def get_session(run_id):
    with get_connection() as conn:
        record = conn.execute("""
            SELECT *
            FROM operator_sessions
            WHERE run_id = ?
        """, (run_id,)).fetchone()

    if record is None:
        return None

    result = dict(record)
    result["request"] = json.loads(result.pop("request_json"))
    result["response"] = json.loads(result.pop("response_json"))
    return result


def stop_session(run_id, stop_id=None):
    if not isinstance(run_id, str) or not run_id.strip():
        raise ValueError("Run ID is required.")

    # Keep the original interface for existing callers and tests.
    if stop_id is None:
        now = datetime.now(timezone.utc).isoformat()

        with get_connection() as conn:
            cursor = conn.execute("""
                UPDATE operator_sessions
                SET status = 'stopped',
                    updated_at = ?
                WHERE run_id = ?
                  AND status = 'active'
            """, (now, run_id))

            return cursor.rowcount == 1

    if not isinstance(stop_id, str) or not stop_id.strip():
        raise ValueError("Stop ID is required.")

    now = datetime.now(timezone.utc).isoformat()

    with get_connection() as conn:
        conn.execute("BEGIN IMMEDIATE")

        # A repeated stop ID must return its original response.
        existing = conn.execute("""
            SELECT run_id, response_json
            FROM stop_requests
            WHERE stop_id = ?
        """, (stop_id,)).fetchone()

        if existing:
            if existing["run_id"] != run_id:
                raise ValueError(
                    "Stop ID has already been used for another run."
                )
            return json.loads(existing["response_json"])

        session = conn.execute("""
            SELECT status
            FROM operator_sessions
            WHERE run_id = ?
        """, (run_id,)).fetchone()

        if session is None:
            response = {
                "stopped": False,
                "open_actions": 0,
            }
        elif session["status"] in {"active", "stopped"}:
            if session["status"] == "active":
                conn.execute("""
                    UPDATE operator_sessions
                    SET status = 'stopped',
                        updated_at = ?
                    WHERE run_id = ?
                      AND status = 'active'
                """, (now, run_id))

            response = {
                "stopped": True,
                "open_actions": 0,
            }
        else:
            response = {
                "stopped": False,
                "open_actions": 0,
            }

        conn.execute("""
            INSERT INTO stop_requests (
                stop_id, run_id, response_json, created_at
            )
            VALUES (?, ?, ?, ?)
        """, (
            stop_id,
            run_id,
            json.dumps(response, sort_keys=True),
            now,
        ))

        return response


initialize_session_store()

def store_world_token(run_id, token):
    from app.policy.secrets import encrypt_secret

    if not isinstance(token, str) or not token:
        raise ValueError("World token is required.")

    encrypted = encrypt_secret(token)

    with get_connection() as conn:
        cursor = conn.execute("""
            UPDATE operator_sessions
            SET world_token_encrypted = ?,
                updated_at = ?
            WHERE run_id = ?
              AND status = 'active'
        """, (
            encrypted,
            datetime.now(timezone.utc).isoformat(),
            run_id,
        ))

        if cursor.rowcount != 1:
            raise ValueError("Active session not found.")

    return True


def get_world_token(run_id):
    from app.policy.secrets import decrypt_secret

    with get_connection() as conn:
        record = conn.execute("""
            SELECT world_token_encrypted
            FROM operator_sessions
            WHERE run_id = ?
        """, (run_id,)).fetchone()

    if record is None or not record["world_token_encrypted"]:
        return None

    return decrypt_secret(record["world_token_encrypted"])


def get_active_session(owner_id="owner-001"):
    if not isinstance(owner_id, str) or not owner_id.strip():
        raise ValueError("Owner ID is required.")

    with get_connection() as conn:
        record = conn.execute("""
            SELECT *
            FROM operator_sessions
            WHERE owner_id = ?
              AND status = 'active'
            ORDER BY created_at DESC
            LIMIT 1
        """, (owner_id,)).fetchone()

    if record is None:
        return None

    result = dict(record)
    result["request"] = json.loads(result.pop("request_json"))
    result["response"] = json.loads(result.pop("response_json"))

    return result


def get_stop_response(stop_id):
    if not isinstance(stop_id, str) or not stop_id.strip():
        raise ValueError("Stop ID is required.")

    with get_connection() as conn:
        record = conn.execute("""
            SELECT response_json
            FROM stop_requests
            WHERE stop_id = ?
        """, (stop_id,)).fetchone()

    if record is None:
        return None

    return json.loads(record["response_json"])


def get_active_session_for_run(run_id, owner_id="owner-001"):
    if not isinstance(run_id, str) or not run_id.strip():
        raise ValueError("Run ID is required.")

    if not isinstance(owner_id, str) or not owner_id.strip():
        raise ValueError("Owner ID is required.")

    session = get_session(run_id)

    if session is None:
        return None

    if session["status"] != "active":
        return None

    if session["owner_id"] != owner_id:
        return None

    return session
