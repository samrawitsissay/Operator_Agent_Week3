from app.policy.engine import evaluate_action
from app.policy.approvals import verify_approval
from app.policy.opt_outs import is_prospect_opted_out


OWNER_ID = "owner-001"

OUTREACH_ACTIONS = {
    "send_approved_outreach",
    "send_message",
    "send_followup",
}


def authorize_action(
    action,
    resource_id,
    agent_id,
    approval_id=None,
    prospect_opted_out=False,
    contains_unsupported_claim=False,
):
    # Check persistent opt-out records.
    persistent_opt_out = (
        action in OUTREACH_ACTIONS
        and is_prospect_opted_out(resource_id)
    )

    effective_opt_out = prospect_opted_out or persistent_opt_out

    preliminary = evaluate_action(
        action=action,
        prospect_opted_out=effective_opt_out,
        contains_unsupported_claim=contains_unsupported_claim,
    )

    if preliminary.tier.value == "never":
        return preliminary

    approval_verified = False

    if approval_id:
        approval_verified = verify_approval(
            approval_id=approval_id,
            action=action,
            resource_id=resource_id,
            expected_owner_id=OWNER_ID,
        )

    return evaluate_action(
        action=action,
        prospect_opted_out=effective_opt_out,
        contains_unsupported_claim=contains_unsupported_claim,
        owner_approval_verified=approval_verified,
    )
