import json
import uuid
from datetime import datetime, timezone

from app.policy.approvals import get_connection


VALID_SCOPES = {
    "owner",
    "company",
    "prospect",
    "session",
}

VALID_SOURCE_TYPES = {
    "owner_instruction",
    "conversation",
    "research",
    "system_event",
    "outcome",
}


def initialize_memory_store():
    with get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS agent_memories (
                memory_id TEXT PRIMARY KEY,
                scope TEXT NOT NULL,
                scope_key TEXT NOT NULL,
                memory_key TEXT NOT NULL,
                value_json TEXT NOT NULL,
                source_type TEXT NOT NULL,
                source_ref TEXT NOT NULL,
                recorded_by TEXT NOT NULL,
                confidence REAL NOT NULL,
                created_at TEXT NOT NULL
            )
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_agent_memories_lookup
            ON agent_memories (scope, scope_key, memory_key, created_at)
        """)


def save_memory(
    scope,
    scope_key,
    memory_key,
    value,
    source_type,
    source_ref,
    recorded_by,
    confidence=1.0,
):
    if scope not in VALID_SCOPES:
        raise ValueError(f"Invalid memory scope: {scope}")

    if source_type not in VALID_SOURCE_TYPES:
        raise ValueError(f"Invalid source type: {source_type}")

    if not scope_key or not memory_key:
        raise ValueError("Scope key and memory key are required.")

    if not source_ref or not recorded_by:
        raise ValueError("Source reference and recorded_by are required.")

    if not isinstance(confidence, (int, float)) or not 0 <= confidence <= 1:
        raise ValueError("Confidence must be between 0 and 1.")

    value_json = json.dumps(value, ensure_ascii=False)
    memory_id = str(uuid.uuid4())
    created_at = datetime.now(timezone.utc).isoformat()

    with get_connection() as conn:
        conn.execute("""
            INSERT INTO agent_memories (
                memory_id,
                scope,
                scope_key,
                memory_key,
                value_json,
                source_type,
                source_ref,
                recorded_by,
                confidence,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            memory_id,
            scope,
            scope_key,
            memory_key,
            value_json,
            source_type,
            source_ref,
            recorded_by,
            confidence,
            created_at,
        ))

    return memory_id


def get_memory(scope, scope_key, memory_key):
    if scope not in VALID_SCOPES:
        raise ValueError(f"Invalid memory scope: {scope}")

    with get_connection() as conn:
        record = conn.execute("""
            SELECT *
            FROM agent_memories
            WHERE scope = ?
              AND scope_key = ?
              AND memory_key = ?
            ORDER BY created_at DESC
            LIMIT 1
        """, (scope, scope_key, memory_key)).fetchone()

    if not record:
        return None

    result = dict(record)
    result["value"] = json.loads(result.pop("value_json"))
    return result


def list_memories(scope, scope_key):
    if scope not in VALID_SCOPES:
        raise ValueError(f"Invalid memory scope: {scope}")

    with get_connection() as conn:
        records = conn.execute("""
            SELECT *
            FROM agent_memories
            WHERE scope = ?
              AND scope_key = ?
            ORDER BY created_at DESC
        """, (scope, scope_key)).fetchall()

    results = []

    for record in records:
        item = dict(record)
        item["value"] = json.loads(item.pop("value_json"))
        results.append(item)

    return results


initialize_memory_store()
