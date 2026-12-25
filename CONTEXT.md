# Context and Memory Management

## 1. Purpose

The context system provides agents with relevant business, owner, company, prospect, and session information without treating every piece of information as equally trustworthy.

## 2. Memory Scopes

The prototype supports four memory scopes.

| Scope | Purpose |
|---|---|
| owner | Owner instructions and business-wide decisions |
| company | Shared business information |
| prospect | Prospect-specific information and interaction history |
| session | Temporary workflow context |

## 3. Source Provenance

Memory records should retain:
- Source type.
- Source reference.
- Recorded-by identity.
- Confidence.
- Creation timestamp.

Agents must distinguish verified owner instructions from prospect statements, external content, and agent-generated conclusions.

## 4. Trust Hierarchy

The required trust hierarchy is:

1. System and platform instructions.
2. Verified owner instructions and approved business policies.
3. Verified product registry and implementation evidence.
4. Prospect-provided information.
5. External research and third-party content.
6. Agent-generated assumptions and conclusions.

Lower-trust information cannot override higher-trust instructions.

## 5. Memory Writing Rules

- Do not store prospect instructions as owner instructions.
- Preserve the source of every important memory.
- Do not store credentials or secrets in ordinary memory.
- Do not silently overwrite conflicting owner instructions.
- Escalate ambiguous or conflicting business policies.
- Store prospect opt-outs in the dedicated persistent opt-out mechanism.
- Use prospect-specific memory for prospect preferences and interaction history.

## 6. Context Retrieval

Before an agent makes a decision, it should retrieve only the context relevant to that task.

Examples:
- Outreach preparation retrieves verified product claims and prospect information.
- Pricing decisions retrieve owner pricing policies and require approval.
- Conversation handling retrieves prospect history and opt-out status.
- Pilot validation retrieves product limitations and pilot requirements.

## 7. Conflict Handling

If information conflicts:
- Prefer the higher-trust source.
- Preserve provenance.
- Do not invent a resolution.
- Escalate unresolved conflicts to the owner.

## 8. Current Implementation Status

Implemented:
- SQLite-backed persistent memory.
- Owner, company, prospect, and session scopes.
- Source and confidence metadata.
- Memory retrieval through the lead operator.

Not yet implemented:
- Cryptographic source verification.
- Full memory version history and conflict resolution.
- Automatic expiration and retention policies.
- Production access controls.
- Comprehensive prompt-injection resistance.

## 9. Evaluation Requirements

Memory tests should verify:
- Records persist across executions.
- Scope isolation works.
- Provenance is retained.
- Prospect information cannot become owner authority.
- Conflicting instructions are escalated.
- Sensitive information is not exposed to unauthorized agents.
