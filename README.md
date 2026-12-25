@'
# Operator Agent Software Sales

A Python-based multi-agent software sales workflow prototype built with LangGraph and SQLite.

The system coordinates prospect research, outreach drafting, conversation handling, pilot request validation, persistent memory, owner approvals, and scheduled task processing.

## Project Status

This is a simulation-oriented prototype. It does not send real prospect messages, execute real payments, or submit real Factory orders.

## Technology Stack

- Python
- LangGraph
- SQLite
- SQLAlchemy
- FastAPI dependencies for planned API integration
- unittest

## Architecture

The system contains one lead operator and four specialist agents:

| Agent | Responsibility |
|---|---|
| Lead Operator | Coordinates tasks and retrieves relevant memory |
| Research Agent | Analyzes supplied prospect information |
| Outreach Agent | Prepares personalized outreach drafts |
| Conversation Agent | Classifies responses and detects opt-outs |
| Pilot Delivery Agent | Validates pilot request completeness |

## Main Components

- `app/agents/`: Agent implementations and workflow graph.
- `app/memory/`: Persistent memory management.
- `app/policy/`: Action policies, approvals, gateway, and opt-out enforcement.
- `app/services/`: Scheduler, event store, and heartbeat.
- `app/tools/`: Agent tools.
- `market/`: Fictional market, prospect, and sales-cycle data.
- `registries/`: Owner, product, and agent registries.
- `scenarios/`: Evaluation scenarios.
- `tests/`: Automated tests.
- `traces/`: Intended location for execution traces.
- `evals/`: Intended location for evaluation results.
- `docs/`: Supporting documentation.

## Installation

Run these commands from the project root in PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
## Week 3 submission evidence
See [SUBMISSION_STATUS.md](SUBMISSION_STATUS.md) for verified implementation, test results, integration status, and outstanding limitations.
