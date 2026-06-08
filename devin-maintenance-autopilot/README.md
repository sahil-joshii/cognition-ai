# Devin Maintenance Autopilot

> **Autonomous Maintenance Control Plane for [Devin](https://devin.ai).**
> Policy-driven triage · Autonomous execution · Evidence-based reporting.

*The unlock is not autonomous coding by itself; the unlock is making autonomous
coding safe, measurable, and repeatable.*

GitHub is the intake layer. **Policy triage** decides what is safe. **Devin** is the
execution engine. This app provides **orchestration, observability, and evidence**.
The dashboard and report give leadership confidence.

---

## Live demo artifacts

| Artifact | Link |
|----------|------|
| Automation repo PR | [cognition-ai PR #1](https://github.com/sahil-joshii/cognition-ai/pull/1) |
| Superset fork issue (docs) | [sahil-joshii/superset #2](https://github.com/sahil-joshii/superset/issues/2) |
| Superset fork issue (tests) | [sahil-joshii/superset #3](https://github.com/sahil-joshii/superset/issues/3) |
| Superset fork issue (security) | [sahil-joshii/superset #7](https://github.com/sahil-joshii/superset/issues/7) |
| Devin-created PR (docs) | [sahil-joshii/superset PR #5](https://github.com/sahil-joshii/superset/pull/5) |
| Devin-created PR (tests) | [sahil-joshii/superset PR #6](https://github.com/sahil-joshii/superset/pull/6) |
| Devin-created PR (security) | [sahil-joshii/superset PR #8](https://github.com/sahil-joshii/superset/pull/8) |
| Devin session (docs) | [Session 7afab35c](https://app.devin.ai/sessions/7afab35ce90f440681eb7a304456ccfb) |
| Devin session (tests) | [Session 767e3ba3](https://app.devin.ai/sessions/767e3ba32a4f4583a8b507f633d18bd6) |
| Devin session (security) | [Session ce28192f](https://app.devin.ai/sessions/ce28192fa3c7485da3613b3cf1f82cae) |
| Devin playbook | [Maintenance Issue Remediation](https://app.devin.ai/settings/playbooks/c102e1ae05b54e50af11b67fb4628c0e) |

---

## Problem

Every engineering team carries a backlog of low-risk maintenance: documentation
drift, missing tests, small config cleanups, minor error-message improvements.
These tasks are individually too small for a sprint and collectively too large to
ignore. The backlog grows, quality degrades, and nobody has time.

## Solution

Devin Maintenance Autopilot is an **Autonomous Maintenance Control Plane** — a
thin, policy-driven orchestration layer between GitHub Issues and the Devin v3 API:

1. A maintainer labels an issue `devin-ready` — the only human gate.
2. The **policy/triage layer** classifies the issue (`AUTO_FIX`, `NEEDS_HUMAN_APPROVAL`,
   `REJECT_TOO_RISKY`) using deterministic rules on labels, keywords, body structure,
   and vagueness — no LLM, fully auditable.
3. For `AUTO_FIX` issues, the app packages the context and **starts a Devin session**
   via the v3 API. `NEEDS_HUMAN_APPROVAL` tasks pause for human review.
4. Devin autonomously branches, investigates, makes the smallest safe change,
   runs relevant checks, and opens a PR — zero remediation logic in this service.
5. A **verification plan** is generated per task (e.g., "Confirm docs changed,
   no production code changed, PR references issue").
6. On completion, **post-run evidence** is captured: files changed, tests run,
   outcome, risk level.
7. `GET /report` returns a leadership report with per-task evidence, success rate,
   estimated engineer minutes saved, and risk assessment.
8. `GET /dashboard` renders a server-side HTML dashboard with summary cards and
   a task evidence table.

## Architecture

See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for the full component
diagram, request lifecycle, status-mapping table, and module map.

```
 GitHub issue (devin-ready)
          │
    ┌─────▼─────────────────────────────────────────────┐
    │   Autonomous Maintenance Control Plane (FastAPI)   │
    │                                                    │
    │   eligibility → policy triage → verification plan  │
    │       │            │                               │
    │       ▼            ▼                               │
    │   AUTO_FIX ──► devin_client ──► Devin v3 API       │
    │   NEEDS_HUMAN ──► pause for approval               │
    │   REJECT ──► mark unsafe                           │
    │       │                                            │
    │       ▼                                            │
    │   services.py (orchestrate + evidence)              │
    │       │ SQLite                                     │
    │   ┌───▼──────────────────────────┐                 │
    │   │  /tasks  /metrics  /report   │                 │
    │   │  /dashboard                  │                 │
    │   └──────────────────────────────┘                 │
    └────────────────────────────────────────────────────┘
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
- Comment when Devin starts working (includes risk score and triage decision).
- Comment on status changes.
- Comment with the PR link when Devin opens one.

### For the engineering leader

**`GET /metrics`** — operational aggregate:
```json
{"total_tasks":3, "completed":1, "needs_human":1, "success_rate":0.5}
```

**`GET /report`** — leadership report with per-task evidence:
```json
{
  "issues_triaged": 3, "auto_approved": 2, "needs_human": 1,
  "sessions_started": 2, "prs_opened": 1, "success_rate": 1.0,
  "estimated_engineer_minutes_saved": 30.0,
  "high_risk_autonomous_changes": 0,
  "tasks": [{"issue_title": "...", "risk_score": 0, "triage_decision": "AUTO_FIX",
             "verification_plan": [...], "evidence": {...}, ...}]
}
```

**`GET /dashboard`** — server-rendered HTML dashboard with summary cards,
task evidence table, and the thesis statement.

This answers: *How many tasks were dispatched? How many were safe to auto-approve?
How many need human attention? What evidence do we have that it worked?*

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

## Evaluator quickstart

```bash
# 1. Build and start
docker compose up --build

# 2. Sync real GitHub state (requires GITHUB_TOKEN in .env)
curl -X POST http://localhost:8000/sync/github

# 3. Open the dashboard
open http://localhost:8000/dashboard

# 4. View the leadership report
curl http://localhost:8000/report

# 5. Run the test suite in a separate terminal
pip install -r requirements.txt && pytest
```

Without `GITHUB_TOKEN`, the dashboard shows an empty state until real GitHub
state can be synced. Without `DEVIN_API_KEY`, the app can still run in
simulation mode without starting paid Devin sessions. The full test suite runs
with zero credentials because external APIs are mocked.

## Simulating an issue event

```bash
curl -X POST http://localhost:8000/simulate/issue \
  -H 'Content-Type: application/json' \
  -d @sample_payloads/simulate_issue.json
```

Then:

```bash
curl http://localhost:8000/tasks          # see all tasks
curl http://localhost:8000/tasks/1        # single task (with triage + evidence)
curl -X POST http://localhost:8000/tasks/1/refresh   # poll Devin
curl http://localhost:8000/metrics        # operational metrics
curl http://localhost:8000/report         # leadership report (JSON)
open http://localhost:8000/dashboard      # leadership dashboard (HTML)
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

## Syncing real GitHub state

The dashboard and report are driven by real GitHub data — no hardcoded
artifacts or seed fixtures. Sync issues and PRs from any target repo:

```bash
# Set environment variables
export GITHUB_TOKEN=<your-fine-grained-PAT>
export TARGET_REPO_FULL_NAME=sahil-joshii/superset

# Start the server
uvicorn app.main:app

# Sync issues + PRs from GitHub
curl -X POST http://localhost:8000/sync/github

# Open the dashboard
open http://localhost:8000/dashboard
```

The sync endpoint:
1. Fetches issues with the `devin-ready` label from the target repo
2. Fetches all PRs (open + closed)
3. Maps PRs to issues via `#N` references in title/body and branch names
4. Runs deterministic policy triage on each issue
5. Extracts Devin session URLs from PR bodies
6. Upserts Task records in the database

If a high-risk issue already has a completed PR, the sync infers
`HUMAN_APPROVED_AFTER_PREFLIGHT` — the policy flagged it as risky, but a
human approved the bounded remediation after preflight analysis.

The sync is idempotent — running it again updates existing records without
duplicating them.

## Documentation

See [`docs/FINAL_REPORT.md`](docs/FINAL_REPORT.md) for the complete project
report with live evidence, business impact, and safety controls.

See [`docs/SUBMISSION_CHECKLIST.md`](docs/SUBMISSION_CHECKLIST.md) for a
requirement-by-requirement delivery checklist.

## Security and safety controls

- **Deterministic policy triage.** Each issue is scored and classified before
  any Devin session starts. `REJECT_TOO_RISKY` issues are blocked automatically.
  `NEEDS_HUMAN_APPROVAL` issues pause for human review. Only `AUTO_FIX` issues
  proceed autonomously.
- **Label gate.** Only issues explicitly labeled `devin-ready` are eligible.
- **Webhook verification.** `X-Hub-Signature-256` HMAC-SHA256 validation.
- **Deduplication.** At most one active task per issue.
- **Verification plans.** Each task gets a generated checklist of expected
  outcomes to verify after Devin finishes.
- **Post-run evidence.** Completed tasks capture files changed, code files,
  tests run, outcome, and risk — auditable by any reviewer.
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
