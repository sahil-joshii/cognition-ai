# Devin Maintenance Autopilot

> Event-driven automation that turns approved GitHub issues into autonomous
> [Devin](https://devin.ai) engineering sessions, tracks the lifecycle, and gives
> engineering leaders visibility into whether autonomous work is working.

**Devin is the remediation engine. This app is orchestration + observability.**

---

## Live demo artifacts

| Artifact | Link |
|----------|------|
| Automation repo PR | [cognition-ai PR #1](https://github.com/sahil-joshii/cognition-ai/pull/1) |
| Superset fork issue | [sahil-joshii/superset #2](https://github.com/sahil-joshii/superset/issues/2) |
| Devin-created PR | [sahil-joshii/superset PR #5](https://github.com/sahil-joshii/superset/pull/5) |
| Devin session | [Session 7afab35c](https://app.devin.ai/sessions/7afab35ce90f440681eb7a304456ccfb) |
| Devin playbook | [Maintenance Issue Remediation](https://app.devin.ai/settings/playbooks/c102e1ae05b54e50af11b67fb4628c0e) |

---

## Problem

Every engineering team carries a backlog of low-risk maintenance: documentation
drift, missing tests, small config cleanups, minor error-message improvements.
These tasks are individually too small for a sprint and collectively too large to
ignore. The backlog grows, quality degrades, and nobody has time.

## Solution

Devin Maintenance Autopilot provides a thin, durable **orchestration layer**
between GitHub Issues and the Devin v3 API:

1. A maintainer labels an issue `devin-ready` — the only human gate.
2. The app receives the event, verifies eligibility, packages the context, and
   **starts a Devin session** via the v3 API.
3. Devin autonomously branches, investigates, makes the smallest safe change,
   runs relevant checks, and opens a PR — all without remediation logic in
   this service.
4. The app tracks the task lifecycle in SQLite and posts observability comments
   on the GitHub issue (start, status changes, PR link).
5. `/tasks` and `/metrics` expose task state and aggregate outcomes for
   dashboards / leadership.

## Architecture

See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for the full component
diagram, request lifecycle, status-mapping table, and module map.

```
 GitHub issue (devin-ready)
          │
    ┌─────▼────────────────────────────────────┐
    │   Devin Maintenance Autopilot (FastAPI)    │
    │   detect → package → dispatch → track     │
    │       ┌───────────┐     ┌──────────┐      │
    │       │ eligibility│     │ devin_client│   │
    │       └─────┬─────┘     └────┬─────┘      │
    │             │    Devin v3    │             │
    │          ┌──▼────────────────▼──┐         │
    │          │  services.py (core)  │         │
    │          └──────────┬───────────┘         │
    │                     │ SQLite              │
    │              ┌──────▼──────┐              │
    │              │  /tasks     │              │
    │              │  /metrics   │              │
    │              └─────────────┘              │
    └───────────────────────────────────────────┘
```

## Why Devin

The hard part — *reading code, deciding what to change, editing safely, running
checks, opening a well-described PR* — is exactly what Devin does. This service
deliberately owns only the **boring, durable parts**: event detection, dedupe,
lifecycle persistence, and reporting.

That separation means the autopilot generalizes instantly: change
`TARGET_REPO_FULL_NAME` and it works on any repository, with zero remediation
code to maintain.

## How the event trigger works

| Path | Source | Signature |
|------|--------|-----------|
| `POST /events/github` | Real GitHub webhook | HMAC-SHA256 verified via `GITHUB_WEBHOOK_SECRET` |
| `POST /simulate/issue` | Local curl / demo | None (dev/demo only) |

Only issues (not PRs) with action `opened`, `labeled`, or `reopened` that carry
the `devin-ready` label pass the eligibility check.

## How Devin sessions are created

The app calls **`POST /v3/organizations/{org}/sessions`** with:

- A standard prompt rendered by `app/prompt.py` (repo URL, issue number, title,
  body, step-by-step instructions, definition of done).
- Optional `tags`, `playbook_id`, `create_as_user_id`, `max_acu_limit`.

No remediation logic. Devin receives the context and runs autonomously.

## Observability

### For the issue thread
- Comment when Devin starts working.
- Comment on status changes.
- Comment with the PR link when Devin opens one.

### For the engineering leader

`GET /metrics` returns:

```json
{
  "total_tasks": 3,
  "started": 3,
  "completed": 1,
  "failed": 0,
  "needs_human": 1,
  "success_rate": 0.5,
  "open_prs": 1,
  "average_duration_minutes": 12,
  "simulated_tasks": 0
}
```

This answers: *How many tasks were dispatched? How many succeeded? How many
require human attention? How quickly are they completing?*

### Task lifecycle

| Status | Meaning |
|--------|---------|
| `queued` | Issue accepted, session not yet created |
| `started` | Devin session created |
| `in_progress` | Devin is actively working |
| `completed` | Devin finished (ideally with a PR) |
| `failed` | Session errored or expired without a result |
| `needs_human` | Devin is blocked and asking for input |

## Running locally

### Prerequisites

- Python 3.12+ (or Docker)
- A `.env` file (copy from `.env.example`)

### Without Docker

```bash
cd devin-maintenance-autopilot
cp .env.example .env          # optionally fill in Devin & GitHub keys
pip install -r requirements.txt
uvicorn app.main:app --reload
```

The app starts in **simulation mode** when `DEVIN_API_KEY` is empty — the full
pipeline works with zero credits.

### With Docker

```bash
cd devin-maintenance-autopilot
cp .env.example .env          # optionally fill in keys
docker compose up --build
```

## Simulating an issue event

```bash
curl -X POST http://localhost:8000/simulate/issue \
  -H 'Content-Type: application/json' \
  -d @sample_payloads/simulate_issue.json
```

Then:

```bash
curl http://localhost:8000/tasks          # see all tasks
curl http://localhost:8000/tasks/1        # single task
curl -X POST http://localhost:8000/tasks/1/refresh   # poll Devin
curl http://localhost:8000/metrics        # leadership dashboard
```

## Using a real GitHub webhook

1. **Expose the server** with a tunnel (ngrok, Cloudflare Tunnel, etc.).
2. In your repo's Settings → Webhooks, add:
   - **Payload URL:** `https://<tunnel>/events/github`
   - **Content type:** `application/json`
   - **Secret:** the same value as `GITHUB_WEBHOOK_SECRET` in `.env`
   - **Events:** select *Issues* only.
3. Label an issue `devin-ready` — the app picks it up within seconds.

## Running tests

```bash
pip install -r requirements.txt
pytest
```

All tests run against an isolated in-memory database in simulation mode. No
network calls, no credentials, no credits.

## Demo script

See [`docs/DEMO_SCRIPT.md`](docs/DEMO_SCRIPT.md) for a scripted 5-minute
walkthrough (What → How → Why → When).

See [`docs/FINAL_REPORT.md`](docs/FINAL_REPORT.md) for the complete project
report with live evidence, business impact, and submission checklist.

## Security and safety controls

- **Label gate.** Only issues explicitly labeled `devin-ready` are eligible.
- **Webhook verification.** `X-Hub-Signature-256` HMAC-SHA256 validation.
- **Deduplication.** At most one active task per issue.
- **ACU cap.** Optional `DEVIN_MAX_ACU_LIMIT` prevents runaway sessions.
- **Prompt safety.** The Devin prompt includes "stop and explain what human input
  is needed" for ambiguous, unsafe, or oversized tasks (→ `needs_human`).
- **No remediation logic.** The app cannot make code changes; only Devin can.
- **Simulation mode.** `DRY_RUN=true` or missing API key → zero credits burned.

## Future extensions

- **Background polling.** A background task (or Celery beat) that refreshes active
  tasks on a timer instead of on-demand.
- **Slack / email digests.** Post `/metrics` to a Slack channel daily.
- **Devin Schedule integration.** A nightly Devin schedule to sweep stale
  `devin-ready` issues and post a summary.
- **Multi-repo support.** Accept events from multiple repos, fan out to the
  appropriate Devin-connected fork.
- **Session analysis.** Use the Devin session events API to produce a structured
  post-run report (what was tried, what failed, risk assessment).

## Environment variables

| Variable | Required | Default | Purpose |
|----------|----------|---------|---------|
| `DEVIN_API_KEY` | Yes (for live) | `""` | Service user API key (`cog_…`) |
| `DEVIN_ORG_ID` | Yes (for live) | `""` | Organization ID |
| `DEVIN_CREATE_AS_USER_ID` | No | `None` | Attribute sessions to a human |
| `GITHUB_TOKEN` | Yes (for comments) | `""` | Token for issue comments |
| `GITHUB_WEBHOOK_SECRET` | Yes (for prod) | `""` | Webhook HMAC secret |
| `DATABASE_URL` | No | `sqlite:///./autopilot.db` | SQLite (or any) DB |
| `TARGET_REPO_FULL_NAME` | Yes | `""` | Fork/repo Devin works in |
| `DRY_RUN` | No | `false` | Force simulation mode |
| `DEVIN_PLAYBOOK_ID` | No | `None` | Pin sessions to a playbook |
| `DEVIN_MAX_ACU_LIMIT` | No | `None` | Cap ACU per session |
