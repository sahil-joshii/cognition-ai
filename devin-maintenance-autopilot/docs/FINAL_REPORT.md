# Final Report — Autonomous Maintenance Control Plane

## Problem

Engineering teams accumulate low-risk maintenance backlog — docs drift, missing
tests, dependency/config cleanup, small code-quality tasks. These items are
individually too small for a sprint and collectively too large to ignore. The
backlog grows, quality degrades, and nobody has time.

There is no system to safely assign this work to an autonomous agent, track its
lifecycle, and report outcomes to engineering leadership.

## Solution

**Devin Maintenance Autopilot** is an **Autonomous Maintenance Control Plane** —
a policy-driven FastAPI service that:

1. Receives GitHub issue events (webhook, simulation, or live GitHub sync).
2. Filters for issues labeled `devin-ready` (the only human gate).
3. **Triages risk** with a deterministic policy layer: `AUTO_FIX`,
   `NEEDS_HUMAN_APPROVAL`, or `REJECT_TOO_RISKY` — no LLM, fully auditable.
4. Generates a **verification plan** per task (what should be true after Devin finishes).
5. For `AUTO_FIX` issues, creates a Devin session via the **v3 REST API**.
6. Tracks the full task lifecycle in SQLite with triage data and post-run **evidence**.
7. Posts observability comments (with risk score and decision) on the GitHub issue.
8. Exposes `/tasks`, `/metrics`, `/report` (leadership JSON), and `/dashboard` (HTML).

**The app contains zero remediation logic.** It does not know how to fix
Superset (or any repository). Devin is the execution engine. Changing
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

**18 modules** | **74 tests** | **10 endpoints** | Dockerfile + docker-compose |
Policy triage | Verification plans | Post-run evidence | Leadership dashboard |
GitHub sync (real data) | Simulation mode (zero credits) | Full architecture docs at `docs/ARCHITECTURE.md`

## Live Demo Evidence

### Session 1: Issue #2 → Documentation fix (end-to-end proof)

| Step | Artifact | Link |
|------|----------|------|
| 1. Issue created | sahil-joshii/superset #2 | [Issue #2](https://github.com/sahil-joshii/superset/issues/2) |
| 2. Label applied | `devin-ready` | visible on issue |
| 3. Autopilot comment | "Devin picked up this issue" | [Comment](https://github.com/sahil-joshii/superset/issues/2#issuecomment-4650552192) |
| 4. Devin session | API-created, playbook-attached | [Session](https://app.devin.ai/sessions/7afab35ce90f440681eb7a304456ccfb) |
| 5. Devin PR | Autonomous fix referencing #2 | [PR #5](https://github.com/sahil-joshii/superset/pull/5) |

### Session 2: Issue #3 → Unit tests for `datetime_to_epoch` (test-only)

| Step | Artifact | Link |
|------|----------|------|
| 1. Issue created | sahil-joshii/superset #3 | [Issue #3](https://github.com/sahil-joshii/superset/issues/3) |
| 2. Label applied | `devin-ready`, `testing` | visible on issue |
| 3. Preflight analysis | Conservative risk assessment | RUN_LIVE_NOW recommendation |
| 4. Devin session | API-created, playbook-attached, ACU-capped at 10 | [Session](https://app.devin.ai/sessions/767e3ba32a4f4583a8b507f633d18bd6) |
| 5. Devin PR | 5 unit tests for `datetime_to_epoch` | [PR #6](https://github.com/sahil-joshii/superset/pull/6) |

**Session 2 details:**
- Target: `datetime_to_epoch` in `superset/utils/dates.py` — pure function, zero prior unit tests
- Files changed: 1 (new test file only: `tests/unit_tests/utils/dates_tests.py`, 53 lines)
- Tests: 5 passed in 0.64s (epoch, naive, tz-aware UTC, tz-aware non-UTC, pre-epoch)
- Production code changes: none
- Policy-driven: preflight analysis confirmed AUTO_FIX, then dispatched with ACU cap

### API call that created session 1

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

### Session 3: Issue #7 → PyJWT security patch (scanner-driven)

| Step | Artifact | Link |
|------|----------|------|
| 1. Scanner finding | `pip-audit` reports 5 CVEs in PyJWT 2.12.0 | PYSEC-2026-175/176/177/178/179 |
| 2. Issue created | sahil-joshii/superset #7 | [Issue #7](https://github.com/sahil-joshii/superset/issues/7) |
| 3. Labels applied | `devin-ready`, `security`, `dependency` | visible on issue |
| 4. Autopilot comment | "Devin picked up this issue" | [Comment](https://github.com/sahil-joshii/superset/issues/7#issuecomment-4651242013) |
| 5. Devin session | API-created, playbook-attached, ACU-capped at 10 | [Session](https://app.devin.ai/sessions/ce28192fa3c7485da3613b3cf1f82cae) |
| 6. Devin PR | `pyjwt==2.12.0` → `pyjwt==2.13.0` | [PR #8](https://github.com/sahil-joshii/superset/pull/8) |

**Session 3 details:**
- Finding: `pip-audit` detected 5 CVEs (HMAC key confusion, SSRF, DoS, algorithm bypass)
- Fix: 1 file, 1 line — `requirements/base.txt` version pin bump
- Verification: `pip-audit | grep pyjwt` → 0 findings (clean)
- Production code changes: none
- Constraint check: `pyproject.toml` says `PyJWT>=2.4.0,<3.0` — 2.13.0 is within range

### All Superset issues

| # | Title | Lane | Risk | Status |
|---|-------|------|------|--------|
| [#2](https://github.com/sahil-joshii/superset/issues/2) | Document pre-commit install step | Documentation | Very low | Completed → [PR #5](https://github.com/sahil-joshii/superset/pull/5) |
| [#3](https://github.com/sahil-joshii/superset/issues/3) | Add unit tests for `datetime_to_epoch` | Testing | Low | Completed → [PR #6](https://github.com/sahil-joshii/superset/pull/6) |
| [#7](https://github.com/sahil-joshii/superset/issues/7) | Upgrade PyJWT to 2.13.0 (5 CVEs) | Security scanner | Very low | Completed → [PR #8](https://github.com/sahil-joshii/superset/pull/8) |
| [#4](https://github.com/sahil-joshii/superset/issues/4) | Improve error message/docstring | Ambiguous | Moderate | NEEDS_HUMAN — no session started |

### Devin playbook

**[Maintenance Issue Remediation](https://app.devin.ai/settings/playbooks/c102e1ae05b54e50af11b67fb4628c0e)** —
a reusable playbook that standardizes the workflow: inspect → branch → fix →
test → PR → report → escalate if unsafe.

## Observability Output

### Simulation flow (complete pipeline, no credits)

```
GET  /health
→ {"status":"ok", "dry_run":true, "required_label":"devin-ready"}

POST /simulate/issue  (docs issue #2)
→ {"accepted":true, "status":"started", "task_id":1,
   "triage_decision":"AUTO_FIX", "risk_score":0, "risk_level":"very_low"}

POST /simulate/issue  (ambiguous issue #4)
→ {"accepted":true, "status":"needs_human",
   "triage_decision":"NEEDS_HUMAN_APPROVAL", "risk_score":55}

POST /tasks/1/refresh
→ {"status":"completed", "evidence":{"files_changed":"documentation files",
   "code_files_changed":"none", "outcome":"review-ready PR"}}

POST /sync/github  (sync real issues + PRs from GitHub API)
→ {"repo":"sahil-joshii/superset", "issues_found":5, "prs_found":3,
   "prs_mapped":3, "tasks_created":5, "tasks_updated":0}

GET  /report
→ {"issues_triaged":5, "auto_approved":4, "human_approved_after_preflight":1,
   "sessions_started":3, "prs_opened":3, "success_rate":1.0,
   "estimated_engineer_minutes_saved":90.0,
   "high_risk_autonomous_changes":0, "tasks":[...]}

GET  /dashboard  → (server-rendered HTML with metrics + pipeline + task table)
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
| **Deterministic policy triage** | Each issue scored 0-100; REJECT blocked, NEEDS_HUMAN paused |
| **Verification plans** | Generated checklist of expected outcomes per task |
| **Post-run evidence** | Files changed, code changed, tests, outcome, risk captured |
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
- **Quantified autonomous throughput.** `/report` provides success rate,
  estimated engineer minutes saved, and per-task evidence.
- **Dashboard.** `/dashboard` renders summary cards and a task evidence table.
- **Risk visibility.** Triage decisions, risk scores, and high-risk autonomous
  change counts surface when autonomous work isn't appropriate.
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
  - [x] Working Dockerized FastAPI project (18 modules, 10 endpoints)
  - [x] 68 passing tests (isolated, mocked GitHub API, zero credentials)
  - [x] Deterministic policy triage (AUTO_FIX / NEEDS_HUMAN / REJECT / HUMAN_APPROVED_AFTER_PREFLIGHT)
  - [x] Verification plan generator per task type
  - [x] Post-run evidence capture (files, tests, outcome, risk)
  - [x] Leadership report (`GET /report`) + dashboard (`GET /dashboard`)
  - [x] `.env.example` with all variables documented
  - [x] `Dockerfile` + `docker-compose.yml`
  - [x] `README.md` with all required sections
  - [x] `docs/ARCHITECTURE.md` (diagram, lifecycle, module map)
  - [x] `docs/FINAL_REPORT.md` (this document)
  - [x] `sample_payloads/` (3 sample payloads)
  - [x] Simulation endpoint (`POST /simulate/issue`)
  - [x] GitHub sync endpoint (`POST /sync/github`) — real data, no seed fixtures
- [x] **Superset fork** — [sahil-joshii/superset](https://github.com/sahil-joshii/superset)
  - [x] 4 issues created with `devin-ready` label (#2 docs, #3 tests, #7 security, #4 ambiguous)
  - [x] 3 Devin PRs opened (#5 docs, #6 tests, #8 security)
  - [x] 1 task correctly held for human review (#4 ambiguous)
- [x] **Devin platform integration**
  - [x] 3 real v3 API sessions created via service user key
  - [x] Playbook "Maintenance Issue Remediation" created and attached
  - [x] Session tags (`maintenance-autopilot`, `issue-N`) applied
  - [x] Observability comments auto-posted on issue threads
- [x] **Live evidence**
  - [x] All artifact links collected in README + this report
  - [x] Dashboard + report driven by real GitHub sync — no hardcoded URLs
  - [x] Security lane correctly shown as HUMAN_APPROVED_AFTER_PREFLIGHT
