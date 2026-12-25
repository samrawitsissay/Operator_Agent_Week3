import json
from datetime import datetime, timezone

from app.policy.approvals import get_connection


VALID_STAGES = {
    "new",
    "research_completed",
    "qualified",
    "disqualified",
    "outreach_drafted",
    "awaiting_approval",
    "outreach_approved",
    "reply_received",
    "pilot_proposed",
    "pilot_ready",
    "completed",
    "opted_out",
}


def initialize_prospect_store():
    with get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS prospect_lifecycle (
                prospect_id TEXT PRIMARY KEY,
                stage TEXT NOT NULL,
                state_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_prospect_lifecycle_stage
            ON prospect_lifecycle (stage)
        """)


def create_or_update_prospect(prospect_id, updates, stage=None):
    if not prospect_id:
        raise ValueError("Prospect ID is required.")

    if not isinstance(updates, dict):
        raise ValueError("Prospect updates must be a dictionary.")

    if stage is not None and stage not in VALID_STAGES:
        raise ValueError(f"Invalid prospect stage: {stage}")

    now = datetime.now(timezone.utc).isoformat()

    with get_connection() as conn:
        conn.execute("BEGIN IMMEDIATE")

        record = conn.execute("""
            SELECT stage, state_json, created_at
            FROM prospect_lifecycle
            WHERE prospect_id = ?
        """, (prospect_id,)).fetchone()

        if record:
            current_state = json.loads(record["state_json"])
            current_stage = record["stage"]
            created_at = record["created_at"]
        else:
            current_state = {}
            current_stage = "new"
            created_at = now

        current_state.update(updates)

        new_stage = stage if stage is not None else current_stage

        conn.execute("""
            INSERT INTO prospect_lifecycle (
                prospect_id, stage, state_json, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(prospect_id) DO UPDATE SET
                stage = excluded.stage,
                state_json = excluded.state_json,
                updated_at = excluded.updated_at
        """, (
            prospect_id,
            new_stage,
            json.dumps(current_state, ensure_ascii=False),
            created_at,
            now,
        ))

    return get_prospect(prospect_id)


def get_prospect(prospect_id):
    if not prospect_id:
        raise ValueError("Prospect ID is required.")

    with get_connection() as conn:
        record = conn.execute("""
            SELECT *
            FROM prospect_lifecycle
            WHERE prospect_id = ?
        """, (prospect_id,)).fetchone()

    if record is None:
        return None

    result = dict(record)
    result["state"] = json.loads(result.pop("state_json"))
    return result


def update_prospect_stage(prospect_id, stage, updates=None):
    if stage not in VALID_STAGES:
        raise ValueError(f"Invalid prospect stage: {stage}")

    if updates is None:
        updates = {}

    if not isinstance(updates, dict):
        raise ValueError("Prospect updates must be a dictionary.")

    existing = get_prospect(prospect_id)

    if existing is None:
        raise ValueError(f"Prospect not found: {prospect_id}")

    return create_or_update_prospect(
        prospect_id=prospect_id,
        updates=updates,
        stage=stage,
    )


def list_prospects(stage=None):
    if stage is not None and stage not in VALID_STAGES:
        raise ValueError(f"Invalid prospect stage: {stage}")

    with get_connection() as conn:
        if stage is None:
            records = conn.execute("""
                SELECT *
                FROM prospect_lifecycle
                ORDER BY updated_at DESC
            """).fetchall()
        else:
            records = conn.execute("""
                SELECT *
                FROM prospect_lifecycle
                WHERE stage = ?
                ORDER BY updated_at DESC
            """, (stage,)).fetchall()

    results = []

    for record in records:
        item = dict(record)
        item["state"] = json.loads(item.pop("state_json"))
        results.append(item)

    return results


initialize_prospect_store()
