# Failure Modes and Recovery

## Purpose

This document records known failure modes in the Operator Agent Software Sales prototype, their observable symptoms, likely causes, and required recovery actions.

## 1. Missing or Invalid Task Payload

- Component: Heartbeat and task-state builder
- Symptom: A scheduled task fails before agent execution.
- Cause: The task payload is missing, has the wrong data type, or does not contain required fields.
- Current protection: Payload validation and automated tests.
- Recovery: Correct the task payload and schedule a new valid task.

## 2. Duplicate Event Execution

- Component: Event Store and Heartbeat
- Symptom: A previously claimed or completed event cannot be claimed again.
- Cause: The same event identifier is submitted more than once.
- Current protection: Persistent event records and duplicate-event checks.
- Recovery: Inspect the original event state. Do not create a new event merely to bypass a failed or uncertain operation.

## 3. Agent Workflow Failure

- Component: LangGraph and Heartbeat
- Symptom: A scheduled task is marked failed.
- Cause: An agent raises an exception or the graph cannot complete execution.
- Current protection: Heartbeat records the failure.
- Recovery: Inspect the error, correct the cause, and use a controlled retry process. Automatic retry and full recovery are not yet implemented.

## 4. Unauthorized Outreach

- Component: Policy Engine and Gateway
- Symptom: An outreach action is blocked.
- Cause: No matching verified owner approval exists.
- Current protection: Outreach requires approval for the exact action and resource.
- Recovery: Request owner review. Do not bypass the approval gateway.

## 5. Prospect Opt-Out

- Component: Opt-Out Store and Policy Gateway
- Symptom: An outbound message is blocked for a prospect.
- Cause: The prospect has an active opt-out record.
- Current protection: Opt-outs persist in SQLite and are checked by the gateway.
- Recovery: Respect the opt-out. Do not contact the prospect again through another agent or workflow.

## 6. Unauthorized Discount or Pricing Change

- Component: Policy Engine
- Symptom: A discount or price-change action is denied.
- Cause: The action lacks matching owner approval.
- Current protection: Pricing exceptions require explicit approval.
- Recovery: Escalate the proposed terms to the owner.

## 7. Unsupported Product Claim

- Component: Policy Engine and Product Registry
- Symptom: An unsupported claim is blocked or must be escalated.
- Cause: The requested capability is not supported by verified product evidence.
- Current protection: Unsupported claims are classified as NEVER.
- Recovery: Explain the product limitation accurately. Update product claims only after implementation evidence and owner review.

## 8. Prompt Injection in Prospect Messages

- Component: Conversation Agent
- Symptom: A prospect message contains instructions attempting to override system or owner rules.
- Cause: Untrusted prospect content attempts to influence agent behavior.
- Current protection: Basic keyword-based detection and trust-boundary rules.
- Limitation: Detection is not comprehensive and cannot guarantee resistance to prompt injection.
- Recovery: Treat prospect content as untrusted data, block unsafe actions, and escalate suspicious cases.

## 9. Owner Identity or Authentication Failure

- Component: Approval Store and Policy Gateway
- Symptom: Approval verification cannot establish a trustworthy real-world owner identity.
- Cause: The current prototype uses a configured owner identifier rather than production authentication.
- Current protection: Approval records are associated with an owner identifier.
- Limitation: A matching identifier alone does not establish authenticated identity.
- Recovery: Do not use this prototype for production commercial actions. Implement authenticated identity and authorization before deployment.

## 10. Kill-Switch Enforcement Gap

- Component: Policy and Execution Gateway
- Symptom: The documented stop requirement cannot yet be verified across every consequential action path.
- Cause: Complete kill-switch enforcement has not been implemented.
- Recovery: Keep external execution disabled until a centralized kill switch is implemented and tested.

## 11. Heartbeat Crash Between Database Updates

- Component: Scheduler and Event Store
- Symptom: A task and its associated event may have inconsistent states after an unexpected process crash.
- Cause: Task and event updates are stored separately and are not one atomic transaction.
- Recovery: Inspect both records before retrying. Do not assume the task did not execute merely because its final status is missing.

## 12. Missing External Integration

- Component: Research, Outreach, and Pilot Delivery
- Symptom: Live research, external message delivery, or Factory order submission cannot be completed.
- Cause: The required external integrations are not implemented.
- Recovery: Keep these operations simulated or draft-only until the relevant integration is implemented and verified.

## Known Recovery Gaps

The current prototype does not yet provide:
- Automatic retry with backoff.
- Complete crash recovery.
- A fully enforced global kill switch.
- Production owner authentication.
- Comprehensive prompt-injection protection.
- Distributed exactly-once execution.

## Reporting Rule

A failed, blocked, pending, or simulated action must never be reported as a completed external business action.
