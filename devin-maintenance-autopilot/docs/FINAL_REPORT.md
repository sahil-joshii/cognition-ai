# Final Report — Devin Maintenance Autopilot

## Problem

Engineering teams accumulate low-risk maintenance backlog — docs drift, missing
tests, dependency/config cleanup, small code-quality tasks. These items are
individually too small for a sprint and collectively too large to ignore. The
backlog grows, quality degrades, and nobody has time.

There is no system to safely assign this work to an autonomous agent, track its
lifecycle, and report outcomes to engineering leadership.

## Solution

**Devin Maintenance Autopilot** is an event-driven FastAPI service that:

1. Receives GitHub issue events (webhook or simulation endpoint).
2. Filters for issues labeled `devin-ready` (the only human gate).
3. Packages the issue into a standard prompt with safe, minimal instructions.
4. Creates a Devin session via the **v3 REST API** (`POST /v3/organizations/{org}/sessions`).
5. Tracks the full task lifecycle in SQLite.
6. Posts observability comments on the GitHub issue (start, status, PR link).
7. Exposes `/tasks` and `/metrics` endpoints for dashboards and leadership.

**The app contains zero remediation logic.** It does not know how to fix
Superset (or any repository). Devin is the remediation engine. Changing
`TARGET_REPO_FULL_NAME` targets any repo with no code changes.

## Architecture

```
 GitHub issue (devin-ready)
          │  webhook / simulation
    ┌─────▼────────────────────────────────────┐
    │   Devin Maintenance Autopilot (FastAPI)    │
    │   detect → package → dispatch → track     │
    │                                            │
    │   eligibility.py   →  deduplication        │
    │   prompt.py        →  standard template    │
    │   devin_client.py  →  Devin v3 API         │
    │   github_client.py →  issue comments       │
    │   services.py      →  orchestration core   │
    │   metrics.py       →  leadership dashboard │
    │                                            │
    │   SQLite: task lifecycle persistence        │
    └─────────────┬────────────────────────────┘
                  │
    ┌─────────────▼────────────────────────────┐
    │         Devin (v3 API session)             │
    │   branch → investigate → edit → test →    │
    │   commit → open PR → report               │
    └───────────────────────────────────────────┘
```

**12 modules** | **30 tests** | **7 endpoints** | Dockerfile + docker-compose |
Simulation mode (zero credits) | Full architecture docs at `docs/ARCHITECTURE.md`

## Live Demo Evidence

### Issue → Session → PR (end-to-end proof)

| Step | Artifact | Link |
|------|----------|------|
| 1. Issue created | sahil-joshii/superset #2 | [Issue #2](https://github.com/sahil-joshii/superset/issues/2) |
| 2. Label applied | `devin-ready` | visible on issue |
| 3. Autopilot comment | "Devin picked up this issue" | [Comment](https://github.com/sahil-joshii/superset/issues/2#issuecomment-4650552192) |
| 4. Devin session | API-created, playbook-attached | [Session](https://app.devin.ai/sessions/7afab35ce90f440681eb7a304456ccfb) |
| 5. Devin PR | Autonomous fix referencing #2 | [PR #5](https://github.com/sahil-joshii/superset/pull/5) |

### API call that created the session

```bash
curl -X POST "https://api.devin.ai/v3/organizations/$DEVIN_ORG_ID/sessions" \
  -H "Authorization: Bearer $DEVIN_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "prompt": "...issue context + standard instructions...",
    "tags": ["maintenance-autopilot", "issue-2"],
    "playbook_id": "playbook-c102e1ae05b54e50af11b67fb4628c0e",
    "title": "Maintenance: Document pre-commit install step (#2)",
    "idempotent": true
  }'
# Response: {"session_id": "7afab35c...", "status": "new"}
```

### Additional Superset issues (ready for future sessions)

| # | Title | Risk |
|---|-------|------|
| [#3](https://github.com/sahil-joshii/superset/issues/3) | Add unit tests for a small pure utility function | Low |
| [#4](https://github.com/sahil-joshii/superset/issues/4) | Improve clarity of one user-facing error message or docstring | Very low |

### Devin playbook

**[Maintenance Issue Remediation](https://app.devin.ai/settings/playbooks/c102e1ae05b54e50af11b67fb4628c0e)** —
a reusable playbook that standardizes the workflow: inspect → branch → fix →
test → PR → report → escalate if unsafe.

## Observability Output

### Simulation flow (complete pipeline, no credits)

```
GET  /health
→ {"status":"ok", "dry_run":true, "required_label":"devin-ready"}

POST /simulate/issue  (with issue #2 payload)
→ {"accepted":true, "status":"started", "task_id":1,
   "devin_session_url":"https://app.devin.ai/sessions/sim-..."}

GET  /tasks
→ [{"id":1, "status":"started", "repo":"sahil-joshii/superset",
    "issue_number":2, "simulated":true}]

POST /tasks/1/refresh
→ {"status":"completed", "pr_url":"...simulated", "completed_at":"..."}

GET  /metrics
→ {"total_tasks":1, "completed":1, "success_rate":1.0,
   "open_prs":1, "average_duration_minutes":0.0}
```

### What the `/metrics` endpoint answers for leadership

| Metric | Question |
|--------|----------|
| `total_tasks` | How many maintenance items have been dispatched? |
| `completed` / `failed` | How many succeeded vs. failed? |
| `needs_human` | How many require human review? |
| `success_rate` | What fraction of settled work succeeded? |
| `open_prs` | How many PRs are waiting for review? |
| `average_duration_minutes` | How fast is autonomous work completing? |

## Safety Controls

| Control | How it works |
|---------|--------------|
| **Label gate** | Only issues with `devin-ready` label are eligible |
| **Webhook verification** | HMAC-SHA256 on `X-Hub-Signature-256` header |
| **Deduplication** | At most one active task per `(repo, issue_number)` |
| **ACU cap** | Optional `DEVIN_MAX_ACU_LIMIT` per session |
| **Prompt safety** | "If unsafe/ambiguous, stop and explain" → `needs_human` |
| **No remediation logic** | The app cannot make code changes; only Devin can |
| **Simulation mode** | `DRY_RUN=true` or no API key → zero credits |
| **Idempotent sessions** | `idempotent: true` prevents duplicates at the API level |

## Business Impact

### For engineering teams
- **Converts maintenance backlog into autonomous work.** Issues that would sit
  for months get resolved in minutes.
- **Human stays in control.** The `devin-ready` label is an explicit approval
  gate. Devin escalates to `needs_human` when work is ambiguous or risky.
- **Zero onboarding cost per repo.** Change one environment variable to target
  a new repository. No codebase-specific logic to maintain.

### For engineering leaders
- **Quantified autonomous throughput.** `/metrics` provides success rate,
  completion times, and PR counts — evidence that the system is working.
- **Risk visibility.** `needs_human` count and `failed` count surface when
  autonomous work isn't appropriate, enabling informed decisions about scope.
- **Cost control.** Optional ACU caps and the `devin-ready` label ensure
  spend is intentional and bounded.

### For the Devin platform story
- **Devin as a core primitive, not a helper.** The app dispatches; Devin does
  the engineering. This is the right separation of concerns.
- **API-first integration.** The v3 REST API, playbooks, session tags, and
  session attribution (`create_as_user_id`) are all exercised as designed.
- **Composable and extensible.** Schedules, batch sessions, session analysis,
  and knowledge management are all natural next steps using existing APIs.

## Future Extensions

| Extension | Effort | Impact |
|-----------|--------|--------|
| Background polling (auto-refresh active tasks) | Small | Removes manual `/refresh` |
| Slack / email digest of `/metrics` | Small | Leadership visibility without dashboard |
| Devin Schedule (nightly sweep of `devin-ready`) | Small | Fully autonomous pipeline |
| Multi-repo support | Medium | One autopilot instance for the whole org |
| Session analysis (post-run structured report) | Medium | Deeper audit of what Devin tried/learned |
| Real-time webhook → WebSocket UI | Medium | Live dashboard for watching tasks progress |
| GitHub Actions integration | Small | Trigger on label via Actions → API, no webhook infra |

## Submission Checklist

- [x] **Automation repo** — [PR #1](https://github.com/sahil-joshii/cognition-ai/pull/1)
  - [x] Working Dockerized FastAPI project (12 modules, 7 endpoints)
  - [x] 30 passing tests (isolated, simulation mode, zero credentials)
  - [x] `.env.example` with all variables documented
  - [x] `Dockerfile` + `docker-compose.yml`
  - [x] `README.md` with all required sections
  - [x] `docs/ARCHITECTURE.md` (diagram, lifecycle, module map)
  - [x] `docs/DEMO_SCRIPT.md` (polished 5-minute Loom script)
  - [x] `docs/FINAL_REPORT.md` (this document)
  - [x] `sample_payloads/` (3 sample payloads)
  - [x] Simulation endpoint (`POST /simulate/issue`)
- [x] **Superset fork** — [sahil-joshii/superset](https://github.com/sahil-joshii/superset)
  - [x] 3 issues created with `devin-ready` label
  - [x] Issue #2 attempted by Devin
  - [x] PR #5 created by Devin, referencing issue #2
- [x] **Devin platform integration**
  - [x] Real v3 API session created via service user key
  - [x] Playbook "Maintenance Issue Remediation" created and attached
  - [x] Session tags (`maintenance-autopilot`, `issue-2`) applied
  - [x] Observability comment auto-posted on issue thread
- [x] **Demo material**
  - [x] 5-minute Loom script (What / How / Why / When)
  - [x] All live artifact links collected in README + this report
