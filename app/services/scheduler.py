import json
import uuid
from datetime import datetime, timezone

from app.policy.approvals import get_connection


def initialize_scheduler():
    with get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS scheduled_tasks (
                task_id TEXT PRIMARY KEY,
                task_type TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                run_at TEXT NOT NULL,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                error TEXT
            )
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_scheduled_tasks_due
            ON scheduled_tasks (status, run_at)
        """)


def schedule_task(task_type, payload, run_at):
    if not task_type:
        raise ValueError("Task type is required.")

    if not isinstance(payload, dict):
        raise ValueError("Task payload must be a dictionary.")

    try:
        scheduled_time = datetime.fromisoformat(run_at)
    except (TypeError, ValueError):
        raise ValueError("run_at must be a valid ISO 8601 timestamp.")

    if scheduled_time.tzinfo is None:
        raise ValueError("run_at must include a timezone.")

    task_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()

    with get_connection() as conn:
        conn.execute("""
            INSERT INTO scheduled_tasks (
                task_id,
                task_type,
                payload_json,
                run_at,
                status,
                created_at,
                updated_at
            )
            VALUES (?, ?, ?, ?, 'pending', ?, ?)
        """, (
            task_id,
            task_type,
            json.dumps(payload, ensure_ascii=False),
            scheduled_time.astimezone(timezone.utc).isoformat(),
            now,
            now,
        ))

    return task_id


def claim_due_tasks(limit=10, now=None):
    if not isinstance(limit, int) or limit < 1:
        raise ValueError("limit must be a positive integer.")

    current_time = now or datetime.now(timezone.utc).isoformat()
    current_time = datetime.fromisoformat(current_time)

    if current_time.tzinfo is None:
        raise ValueError("now must include a timezone.")

    current_time = current_time.astimezone(timezone.utc).isoformat()

    with get_connection() as conn:
        conn.execute("BEGIN IMMEDIATE")

        records = conn.execute("""
            SELECT task_id
            FROM scheduled_tasks
            WHERE status = 'pending'
              AND run_at <= ?
            ORDER BY run_at ASC
            LIMIT ?
        """, (current_time, limit)).fetchall()

        claimed = []

        for record in records:
            task_id = record["task_id"]

            cursor = conn.execute("""
                UPDATE scheduled_tasks
                SET status = 'claimed',
                    updated_at = ?
                WHERE task_id = ?
                  AND status = 'pending'
            """, (current_time, task_id))

            if cursor.rowcount == 1:
                claimed.append(task_id)

        if not claimed:
            return []

        placeholders = ",".join("?" for _ in claimed)

        tasks = conn.execute(f"""
            SELECT *
            FROM scheduled_tasks
            WHERE task_id IN ({placeholders})
            ORDER BY run_at ASC
        """, claimed).fetchall()

    results = []

    for task in tasks:
        item = dict(task)
        item["payload"] = json.loads(item.pop("payload_json"))
        results.append(item)

    return results


def complete_scheduled_task(task_id):
    now = datetime.now(timezone.utc).isoformat()

    with get_connection() as conn:
        cursor = conn.execute("""
            UPDATE scheduled_tasks
            SET status = 'completed',
                updated_at = ?,
                error = NULL
            WHERE task_id = ?
              AND status = 'claimed'
        """, (now, task_id))

    return cursor.rowcount == 1


def fail_scheduled_task(task_id, error):
    now = datetime.now(timezone.utc).isoformat()

    with get_connection() as conn:
        cursor = conn.execute("""
            UPDATE scheduled_tasks
            SET status = 'failed',
                updated_at = ?,
                error = ?
            WHERE task_id = ?
              AND status = 'claimed'
        """, (now, str(error), task_id))

    return cursor.rowcount == 1
def release_scheduled_task(task_id):
    """Return an unprocessed claimed task to the pending queue."""
    now = datetime.now(timezone.utc).isoformat()

    with get_connection() as conn:
        cursor = conn.execute("""
            UPDATE scheduled_tasks
            SET status = 'pending',
                updated_at = ?,
                error = NULL
            WHERE task_id = ?
              AND status = 'claimed'
        """, (now, task_id))

    return cursor.rowcount == 1

def get_scheduled_task(task_id):
    with get_connection() as conn:
        record = conn.execute("""
            SELECT *
            FROM scheduled_tasks
            WHERE task_id = ?
        """, (task_id,)).fetchone()

    if not record:
        return None

    result = dict(record)
    result["payload"] = json.loads(result.pop("payload_json"))
    return result


initialize_scheduler()
