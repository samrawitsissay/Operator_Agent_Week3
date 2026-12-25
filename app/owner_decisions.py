import argparse
import json
from pathlib import Path

from app.policy import approvals


OWNER_REGISTRY = Path("registries/owners.json")


def get_owner_id():
    data = json.loads(OWNER_REGISTRY.read_text(encoding="utf-8"))
    owners = data.get("owners", [])

    if len(owners) != 1:
        raise RuntimeError("Expected exactly one configured owner.")

    return owners[0]["owner_id"]


def list_pending():
    with approvals.get_connection() as conn:
        rows = conn.execute("""
            SELECT approval_id, action, resource_id,
                   requested_by, created_at
            FROM approvals
            WHERE status = 'pending'
            ORDER BY created_at
        """).fetchall()

    if not rows:
        print("No pending approval requests.")
        return

    print(f"Pending approvals: {len(rows)}")

    for row in rows:
        print("-" * 60)
        print("Approval ID:", row["approval_id"])
        print("Action:", row["action"])
        print("Resource:", row["resource_id"])
        print("Requested by:", row["requested_by"])
        print("Created:", row["created_at"])


def decide(approval_id, decision):
    owner_id = get_owner_id()

    with approvals.get_connection() as conn:
        record = conn.execute("""
            SELECT action, resource_id, status
            FROM approvals
            WHERE approval_id = ?
        """, (approval_id,)).fetchone()

    if record is None:
        raise ValueError("Approval request does not exist.")

    if record["status"] != "pending":
        raise ValueError("This approval has already been decided.")

    approvals.decide_approval(
        approval_id=approval_id,
        decision=decision,
        decided_by=owner_id,
        expected_owner_id=owner_id
    )

    verified = (
        decision == "approved"
        and approvals.verify_approval(
            approval_id,
            record["action"],
            record["resource_id"],
            owner_id
        )
    )

    print("Decision recorded:", decision)
    print("Approval ID:", approval_id)
    print("Owner ID:", owner_id)
    print("Approval verified:", verified)
    print("Business action executed: False")


def main():
    parser = argparse.ArgumentParser(
        description="Local simulated owner approval manager."
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("list", help="List pending approvals.")

    decide_parser = subparsers.add_parser(
        "decide",
        help="Approve or reject a pending request."
    )
    decide_parser.add_argument("approval_id")
    decide_parser.add_argument(
        "decision",
        choices=["approved", "rejected"]
    )

    args = parser.parse_args()

    if args.command == "list":
        list_pending()
    elif args.command == "decide":
        decide(args.approval_id, args.decision)


if __name__ == "__main__":
    main()
