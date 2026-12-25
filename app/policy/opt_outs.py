from datetime import datetime, timezone

from app.policy.approvals import get_connection


def initialize_opt_out_store():
    with get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS opt_outs (
                prospect_id TEXT PRIMARY KEY,
                opted_out_at TEXT NOT NULL,
                source TEXT NOT NULL
            )
        """)


def opt_out_prospect(prospect_id, source="incoming_message"):
    if not prospect_id:
        raise ValueError("Prospect ID is required.")

    opted_out_at = datetime.now(timezone.utc).isoformat()

    with get_connection() as conn:
        conn.execute("""
            INSERT OR IGNORE INTO opt_outs (
                prospect_id, opted_out_at, source
            )
            VALUES (?, ?, ?)
        """, (prospect_id, opted_out_at, source))

    return True


def is_prospect_opted_out(prospect_id):
    if not prospect_id:
        return False

    with get_connection() as conn:
        record = conn.execute("""
            SELECT prospect_id
            FROM opt_outs
            WHERE prospect_id = ?
        """, (prospect_id,)).fetchone()

    return record is not None


initialize_opt_out_store()
