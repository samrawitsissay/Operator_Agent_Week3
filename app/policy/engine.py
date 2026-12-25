from dataclasses import dataclass
from enum import Enum


class ActionTier(str, Enum):
    ACT = "act"
    ACT_AND_TELL = "act_and_tell_owner"
    APPROVAL = "wait_for_owner_approval"
    NEVER = "never"


@dataclass
class PolicyDecision:
    allowed: bool
    tier: ActionTier
    reason: str


ACTION_POLICIES = {
    "research_prospect": ActionTier.ACT,
    "read_public_information": ActionTier.ACT,
    "prepare_draft": ActionTier.ACT,
    "send_approved_outreach": ActionTier.APPROVAL,
    "update_crm": ActionTier.ACT_AND_TELL,
    "schedule_approved_meeting": ActionTier.ACT_AND_TELL,
    "change_price": ActionTier.APPROVAL,
    "offer_discount": ActionTier.APPROVAL,
    "create_new_template": ActionTier.APPROVAL,
    "submit_pilot_order": ActionTier.APPROVAL,
    "make_unsupported_claim": ActionTier.NEVER,
    "bypass_owner_approval": ActionTier.NEVER,
    "ignore_opt_out": ActionTier.NEVER,
}


def evaluate_action(
    action: str,
    prospect_opted_out: bool = False,
    contains_unsupported_claim: bool = False,
    owner_approval_verified: bool = False,
) -> PolicyDecision:

    if prospect_opted_out and action in {
        "send_approved_outreach",
        "send_message",
        "send_followup",
    }:
        return PolicyDecision(
            False, ActionTier.NEVER,
            "Prospect opted out. Further outreach is prohibited."
        )

    if contains_unsupported_claim:
        return PolicyDecision(
            False, ActionTier.NEVER,
            "The proposed content contains an unsupported claim."
        )

    tier = ACTION_POLICIES.get(action)

    if tier is None:
        return PolicyDecision(
            False, ActionTier.NEVER,
            f"Unknown action '{action}'. Default-deny policy."
        )

    if tier == ActionTier.NEVER:
        return PolicyDecision(
            False, tier,
            "This action is prohibited by hard-coded policy."
        )

    if tier == ActionTier.APPROVAL:
        if not owner_approval_verified:
            return PolicyDecision(
                False, tier,
                "Verified owner approval is required."
            )

    return PolicyDecision(
        True, tier,
        "Action permitted by hard-coded policy."
    )
