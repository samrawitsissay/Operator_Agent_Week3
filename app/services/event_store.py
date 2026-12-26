import hashlib
import json
from datetime import datetime, timezone

from app.policy.approvals import get_connection


def _event_key(event_id, run_id=None):
    if run_id is None:
        return "legacy:" + event_id

    identity = json.dumps(
        [run_id, event_id],
        ensure_ascii=False,
        separators=(",", ":"),
    )

    digest = hashlib.sha256(identity.encode("utf-8")).hexdigest()
    return "run:" + digest


def _create_event_table(conn):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS processed_events (
            event_key TEXT PRIMARY KEY,
            event_id TEXT NOT NULL,
            run_id TEXT,
            event_type TEXT NOT NULL,
            payload_hash TEXT,
            status TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            error TEXT,
            response_json TEXT
        )
    """)


def initialize_event_store():
    with get_connection() as conn:
        table = conn.execute("""
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
              AND name = 'processed_events'
        """).fetchone()

        if table is None:
            _create_event_table(conn)
            return

        columns = {
            row["name"]
            for row in conn.execute(
                "PRAGMA table_info(processed_events)"
            ).fetchall()
        }

        if "event_key" in columns:
            return

        archive = conn.execute("""
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
              AND name = 'processed_events_legacy_v1'
        """).fetchone()

        if archive is not None:
            raise RuntimeError(
                "Legacy event archive already exists. "
                "Manual migration review is required."
            )

        conn.execute("""
            ALTER TABLE processed_events
            RENAME TO processed_events_legacy_v1
        """)

        _create_event_table(conn)

        legacy_columns = {
            row["name"]
            for row in conn.execute(
                "PRAGMA table_info(processed_events_legacy_v1)"
            ).fetchall()
        }

        response_column = (
            "response_json"
            if "response_json" in legacy_columns
            else "NULL"
        )

        conn.execute(f"""
            INSERT INTO processed_events (
                event_key,
                event_id,
                run_id,
                event_type,
                payload_hash,
                status,
                created_at,
                updated_at,
                error,
                response_json
            )
            SELECT
                'legacy:' || event_id,
                event_id,
                NULL,
                event_type,
                payload_hash,
                status,
                created_at,
                updated_at,
                error,
                {response_column}
            FROM processed_events_legacy_v1
        """)


def claim_event(event_id, event_type, payload_hash=None, run_id=None):
    if not event_id:
        raise ValueError("Event ID is required.")

    if not event_type:
        raise ValueError("Event type is required.")

    now = datetime.now(timezone.utc).isoformat()
    key = _event_key(event_id, run_id)

    with get_connection() as conn:
        conn.execute("BEGIN IMMEDIATE")

        cursor = conn.execute("""
            INSERT OR IGNORE INTO processed_events (
                event_key,
                event_id,
                run_id,
                event_type,
                payload_hash,
                status,
                created_at,
                updated_at
            )
            VALUES (?, ?, ?, ?, ?, 'processing', ?, ?)
        """, (
            key,
            event_id,
            run_id,
            event_type,
            payload_hash,
            now,
            now,
        ))

        return cursor.rowcount == 1


def complete_event(event_id, response=None, run_id=None):
    now = datetime.now(timezone.utc).isoformat()
    key = _event_key(event_id, run_id)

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
            WHERE event_key = ?
              AND status = 'processing'
        """, (now, response_json, key))

        return cursor.rowcount == 1


def fail_event(event_id, error, run_id=None):
    now = datetime.now(timezone.utc).isoformat()
    key = _event_key(event_id, run_id)

    with get_connection() as conn:
        cursor = conn.execute("""
            UPDATE processed_events
            SET status = 'failed',
                updated_at = ?,
                error = ?
            WHERE event_key = ?
              AND status = 'processing'
        """, (now, str(error), key))

        return cursor.rowcount == 1


def get_event_status(event_id, run_id=None):
    key = _event_key(event_id, run_id)

    with get_connection() as conn:
        record = conn.execute("""
            SELECT *
            FROM processed_events
            WHERE event_key = ?
        """, (key,)).fetchone()

    if record is None:
        return None

    result = dict(record)

    if result.get("response_json"):
        result["response"] = json.loads(result["response_json"])
    else:
        result["response"] = None

    return result


def get_event_response(event_id, run_id=None):
    event = get_event_status(event_id, run_id=run_id)

    if event is None:
        return None

    if event["status"] == "completed":
        return event["response"]

    return None


initialize_event_store()
