import sqlite3
import uuid
from pathlib import Path
from datetime import datetime, timezone
from contextlib import contextmanager

from app.policy.auth import verify_owner_session


DB_PATH = Path("data/operator_agent.db")


@contextmanager
def get_connection():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row

    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def initialize_approval_store():
    with get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS approvals (
                approval_id TEXT PRIMARY KEY,
                action TEXT NOT NULL,
                resource_id TEXT NOT NULL,
                requested_by TEXT NOT NULL,
                status TEXT NOT NULL,
                decided_by TEXT,
                created_at TEXT NOT NULL,
                decided_at TEXT
            )
        """)


def request_approval(action, resource_id, requested_by):
    if not action or not resource_id or not requested_by:
        raise ValueError(
            "Action, resource ID, and requester are required."
        )

    approval_id = str(uuid.uuid4())
    created_at = datetime.now(timezone.utc).isoformat()

    with get_connection() as conn:
        conn.execute("""
            INSERT INTO approvals (
                approval_id,
                action,
                resource_id,
                requested_by,
                status,
                created_at
            )
            VALUES (?, ?, ?, ?, 'pending', ?)
        """, (
            approval_id,
            action,
            resource_id,
            requested_by,
            created_at,
        ))

    return approval_id


def decide_approval(approval_id, decision, session_token):
    authenticated_owner_id = verify_owner_session(session_token)

    if authenticated_owner_id is None:
        raise PermissionError(
            "A valid authenticated owner session is required."
        )

    if decision not in {"approved", "rejected"}:
        raise ValueError("Decision must be approved or rejected.")

    decided_at = datetime.now(timezone.utc).isoformat()

    with get_connection() as conn:
        cursor = conn.execute("""
            UPDATE approvals
            SET status = ?,
                decided_by = ?,
                decided_at = ?
            WHERE approval_id = ?
              AND status = 'pending'
        """, (
            decision,
            authenticated_owner_id,
            decided_at,
            approval_id,
        ))

        if cursor.rowcount != 1:
            raise ValueError(
                "Approval not found or already decided."
            )

    return True


def verify_approval(
    approval_id,
    action,
    resource_id,
    expected_owner_id,
):
    with get_connection() as conn:
        record = conn.execute("""
            SELECT *
            FROM approvals
            WHERE approval_id = ?
        """, (approval_id,)).fetchone()

    if record is None:
        return False

    return (
        record["status"] == "approved"
        and record["action"] == action
        and record["resource_id"] == resource_id
        and record["decided_by"] == expected_owner_id
    )


initialize_approval_store()