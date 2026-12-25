
import json
from datetime import datetime, timezone

from app.policy.approvals import get_connection


def initialize_event_store():
    with get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS processed_events (
                event_id TEXT PRIMARY KEY,
                event_type TEXT NOT NULL,
                payload_hash TEXT,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                error TEXT,
                response_json TEXT
            )
        """)

        # Upgrade existing databases without losing event history.
        columns = {
            row["name"]
            for row in conn.execute(
                "PRAGMA table_info(processed_events)"
            ).fetchall()
        }

        if "response_json" not in columns:
            conn.execute("""
                ALTER TABLE processed_events
                ADD COLUMN response_json TEXT
            """)


def claim_event(event_id, event_type, payload_hash=None):
    if not event_id:
        raise ValueError("Event ID is required.")

    if not event_type:
        raise ValueError("Event type is required.")

    now = datetime.now(timezone.utc).isoformat()

    with get_connection() as conn:
        conn.execute("BEGIN IMMEDIATE")

        cursor = conn.execute("""
            INSERT OR IGNORE INTO processed_events (
                event_id,
                event_type,
                payload_hash,
                status,
                created_at,
                updated_at
            )
            VALUES (?, ?, ?, 'processing', ?, ?)
        """, (
            event_id,
            event_type,
            payload_hash,
            now,
            now,
        ))

        return cursor.rowcount == 1


def complete_event(event_id, response=None):
    now = datetime.now(timezone.utc).isoformat()

    response_json = (
        json.dumps(response, sort_keys=True)
        if response is not None
        else None
    )

    with get_connection() as conn:
        cursor = conn.execute("""
            UPDATE processed_events
            SET status = 'completed',
                updated_at = ?,
                error = NULL,
                response_json = ?
            WHERE event_id = ?
              AND status = 'processing'
        """, (now, response_json, event_id))

        return cursor.rowcount == 1


def fail_event(event_id, error):
    now = datetime.now(timezone.utc).isoformat()

    with get_connection() as conn:
        cursor = conn.execute("""
            UPDATE processed_events
            SET status = 'failed',
                updated_at = ?,
                error = ?
            WHERE event_id = ?
              AND status = 'processing'
        """, (now, str(error), event_id))

        return cursor.rowcount == 1


def get_event_status(event_id):
    with get_connection() as conn:
        record = conn.execute("""
            SELECT *
            FROM processed_events
            WHERE event_id = ?
        """, (event_id,)).fetchone()

    if record is None:
        return None

    result = dict(record)

    if result.get("response_json"):
        result["response"] = json.loads(result["response_json"])
    else:
        result["response"] = None

    return result

def get_event_response(event_id):
    event = get_event_status(event_id)

    if event is None:
        return None

    if event["status"] == "completed":
        return event["response"]

    return None
initialize_event_store()
