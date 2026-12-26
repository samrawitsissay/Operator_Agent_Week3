# Product Claims and Evidence

## 1. Purpose

This document defines which capabilities may be represented as existing, which are proposed, and which remain unverified.

## 2. Verified Existing Prototype

Product: Verified Delivery Harness

Status: Existing prototype, supported by the separate Week 2 repository.

Documented capabilities:
- Validates unresolved product requirements against conservative operational defaults.
- Stores versioned product mold records.
- Processes eligible queued orders.
- Separates build readiness from final release approval.

Evidence:
- Week 2 repository implementation.
- order_worker.py
- mold_store.py
- Release-gate implementation.

Limitations:
- Does not guarantee successful delivery.
- Build readiness does not mean final release authorization.
- Production security and deployment require independent verification.

## 3. Operator Agent Prototype

Status: Local implementation with automated test coverage.

Verified local capabilities:
- Coordinates specialist agents through a LangGraph workflow.
- Retrieves persistent memory using defined scopes.
- Enforces configured action policies.
- Records and verifies simulated owner approvals.
- Persists prospect opt-outs.
- Schedules and claims tasks.
- Records processed events and failures.
- Executes scheduled tasks through the heartbeat workflow.

Evidence:
- Application source code.
- Automated unittest suite.
- Latest recorded test run: 127 tests passed.

## 4. Proposed Capabilities

Release-Readiness Review:
- Status: Proposed.
- Automated implementation: Not verified.
- Must not be advertised as an existing automated service.

## 5. Unverified or Incomplete Capabilities

The following claims must not be made:
- Live prospect research.
- Automatic external outreach.
- Production-grade owner authentication.
- Comprehensive prompt-injection protection.
- Fully enforced global kill switch.
- Guaranteed exactly-once execution.
- Automatic crash recovery and retry.
- Completed Factory API integration.
- Production deployment readiness.

## 6. Sales and Marketing Rules

1. Make claims only when supported by implementation evidence.
2. Distinguish prototypes from production services.
3. Never promise guaranteed delivery.
4. Never represent proposed capabilities as implemented.
5. Disclose relevant limitations before proposing a pilot.
6. Require owner approval for pricing exceptions and consequential business actions.

## 7. Evidence Maintenance

Update this document whenever a capability changes status.

A passing unit test alone is not sufficient evidence of production readiness.
## Evaluation Qualification

The 127 passing tests demonstrate local automated test coverage only.

They do not prove:
- Production reliability.
- Complete prompt-injection resistance.
- Successful real-world delivery.
- A passing Sim Hours evaluation.
- Complete kill-switch enforcement.

The latest Sim Hours evaluation remains unverified while its run is open.