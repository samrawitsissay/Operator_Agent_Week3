# System Architecture

## 1. Overview

Operator Agent Software Sales is a prototype multi-agent system for managing a software sales workflow with owner-controlled actions, persistent memory, policy enforcement, and scheduled task processing.

The system uses Python, LangGraph, and SQLite.

## 2. Agent Architecture

### Lead Operator
File: `app/agents/lead_operator.py`

Responsibilities:
- Receives workflow tasks.
- Retrieves relevant owner memories.
- Routes work to specialist agents.
- Coordinates workflow execution.
- Records execution information.

### Research Agent
File: `app/agents/research_agent.py`

Responsibilities:
- Processes supplied prospect information.
- Identifies business needs.
- Records known objections.
- Assesses potential product fit.

Current limitation: Research is deterministic and uses supplied data. Live external research is not implemented.

### Outreach Agent
File: `app/agents/outreach_agent.py`

Responsibilities:
- Prepares outreach drafts.
- Uses research results.
- References product information.
- Routes drafts for owner review.

Current limitation: It does not send external messages.

### Conversation Agent
File: `app/agents/conversation_agent.py`

Responsibilities:
- Classifies incoming messages.
- Detects opt-out requests.
- Identifies objections and discount requests.
- Recognizes potential prompt injection attempts.

Current limitation: Classification uses keyword-based logic and is not a complete security solution.

### Pilot Delivery Agent
File: `app/agents/pilot_delivery_agent.py`

Responsibilities:
- Validates pilot delivery requests.
- Checks required information.
- Applies conservative defaults.
- Determines whether a request is ready for further review.

Current limitation: It does not submit Factory orders or execute external delivery operations.

## 3. Workflow Orchestration

File: `app/agents/graph.py`

LangGraph connects the lead operator to four specialist agents.

The lead operator selects the specialist based on task type. The specialist returns its result to the workflow.

## 4. Policy and Governance

Directory: `app/policy/`

Components:
- `engine.py`: Action tiers and default-deny policy evaluation.
- `approvals.py`: SQLite-based approval records.
- `gateway.py`: Action authorization.
- `opt_outs.py`: Persistent prospect opt-out records.

Action tiers:
- ACT
- ACT_AND_TELL
- APPROVAL
- NEVER

Owner identity is currently represented by a prototype identifier. Production authentication is not implemented.

## 5. Memory Architecture

Directory: `app/memory/`

The memory store uses SQLite and supports:
- Owner memory.
- Company memory.
- Prospect memory.
- Session memory.

Memory records include:
- Scope and scope key.
- Key and JSON value.
- Source type.
- Source reference.
- Recorded-by identity.
- Confidence.
- Timestamp.

Memory is persistent across application executions.

## 6. Scheduling and Event Processing

Directory: `app/services/`

### Scheduler
`scheduler.py` stores scheduled tasks and claims due work using SQLite transactions.

### Event Store
`event_store.py` tracks event processing states and prevents duplicate event claims.

### Heartbeat
`heartbeat.py` claims scheduled tasks, builds task state, invokes the LangGraph workflow, and records completion or failure.

Current limitation: Heartbeat execution is triggered by calling the function. A continuously running production worker and full crash-recovery mechanism are not yet implemented.

## 7. Persistence

Database: `data/operator_agent.db`

SQLite stores:
- Approval records.
- Opt-out records.
- Agent memories.
- Scheduled tasks.
- Processed events.

Database files are excluded from Git. Tests use temporary databases where appropriate.

## 8. Testing

Directory: `tests/`

The test suite covers:
- Policy decisions.
- Approval verification.
- Persistent opt-outs.
- Event deduplication.
- Memory persistence.
- Lead operator routing.
- Scheduler behavior.
- Heartbeat processing.
- End-to-end heartbeat integration.

Latest recorded test result: 44 tests passed.

## 9. External Integrations

The current Week 3 prototype does not yet provide:
- A production CRM integration.
- An operational email provider integration.
- A live model-provider execution path.
- A registered Operator endpoint.
- A completed Factory contract integration.

These are future integration tasks, not verified current capabilities.

## 10. Security Limitations

The prototype includes policy checks, approval records, opt-out persistence, and untrusted-input handling.

However:
- Owner authentication is not implemented.
- Owner IDs are hardcoded in parts of the application.
- Prompt injection detection is not comprehensive.
- Production secrets management is not implemented.
- Distributed exactly-once execution is not guaranteed.

These limitations must remain visible in project claims and evaluation results.
