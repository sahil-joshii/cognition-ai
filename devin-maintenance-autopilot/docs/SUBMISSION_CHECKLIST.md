# Submission Checklist

## Working project

- [x] Dockerized FastAPI app (`Dockerfile` + `docker-compose.yml`)
- [x] `docker compose up --build` starts the app on port 8000
- [x] `GET /health` returns `{"status": "ok"}`
- [x] `POST /sync/github` syncs real GitHub state into the app database
- [x] `GET /dashboard` renders the operator dashboard (HTML)
- [x] `GET /report` returns the leadership/evidence report (JSON)
- [x] `pytest` — 74 tests pass with zero credentials

## Devin automation

- [x] Devin API client (`app/devin_client.py`) — `create_session()`, `get_session()`
- [x] App programmatically creates Devin sessions via `POST /v3/organizations/{org}/sessions`
- [x] App refreshes/manages Devin session status via `POST /tasks/{id}/refresh`
- [x] Devin is the sole execution engine — the app contains no remediation logic
- [x] The app owns: event intake, eligibility, policy triage, orchestration, evidence capture, reporting
- [x] No Superset-specific code — swapping `TARGET_REPO_FULL_NAME` works with any repo

## Superset fork and selected issues

| Artifact | Link |
|----------|------|
| Superset fork | https://github.com/sahil-joshii/superset |
| Issue #2 — Document pre-commit install step | https://github.com/sahil-joshii/superset/issues/2 |
| Issue #3 — Add unit tests for `datetime_to_epoch` | https://github.com/sahil-joshii/superset/issues/3 |
| Issue #4 — Improve clarity of error message (ambiguous / held) | https://github.com/sahil-joshii/superset/issues/4 |
| Issue #7 — Upgrade PyJWT to 2.13.0 (5 CVEs) | https://github.com/sahil-joshii/superset/issues/7 |
| Issue #1 — Duplicate of #2 (excluded from control-plane view) | https://github.com/sahil-joshii/superset/issues/1 |

## Remediation evidence

| Issue | Decision | Devin Session | PR | Outcome |
|-------|----------|---------------|-----|---------|
| #2 docs | AUTO_FIX | [Session 7afab35c](https://app.devin.ai/sessions/7afab35ce90f440681eb7a304456ccfb) | [PR #5](https://github.com/sahil-joshii/superset/pull/5) | Completed |
| #3 tests | AUTO_FIX | [Session 767e3ba3](https://app.devin.ai/sessions/767e3ba32a4f4583a8b507f633d18bd6) | [PR #6](https://github.com/sahil-joshii/superset/pull/6) | Completed |
| #7 security | HUMAN_APPROVED_AFTER_PREFLIGHT | [Session ce28192f](https://app.devin.ai/sessions/ce28192fa3c7485da3613b3cf1f82cae) | [PR #8](https://github.com/sahil-joshii/superset/pull/8) | Completed |
| #4 ambiguous | NEEDS_HUMAN | — | — | Held for human clarification |

## Observability

- [x] Dashboard metric cards (issues triaged, auto-approved, preflight, PRs, sessions, high-risk)
- [x] Pipeline strip (Intake → Policy Triage → Devin Session → PR Opened → Evidence Captured)
- [x] Activity & Evidence Timeline (sync summary, policy decisions, session completions, evidence, held tasks)
- [x] Work table with filter chips (All, Auto-fix, Needs human, Completed, Security, Testing, Docs)
- [x] Footer proof points (0 high-risk, 3 PRs, 1 scanner finding, 1 held)
- [x] `GET /report` JSON with per-task evidence, success rate, minutes saved
- [x] Task status records in SQLite (queued → started → in_progress → completed/failed/needs_human)
- [x] Evidence records (files changed, tests passed, verification method, PR link, session link)
- [x] Dashboard/report sourced from real GitHub sync — no seed data, no hardcoded artifacts

## Final dashboard/report counts

| Metric | Value |
|--------|-------|
| Issues/findings triaged | 4 |
| Auto-approved | 2 |
| Human-approved after preflight | 1 |
| Held for clarification | 1 |
| Devin sessions started | 3 |
| PRs opened | 3 |
| Evidence records captured | 3 |
| Scanner-driven security finding remediated | 1 |
| High-risk autonomous changes | 0 |
| Tests passing | 74 |

## Security and reproducibility

- [x] No secrets committed (`.env` and `*.db` in `.gitignore`)
- [x] Tokens loaded from environment variables only (`pydantic-settings`)
- [x] External APIs mocked in all tests — zero network calls, zero credentials
- [x] No hardcoded live evidence in templates or business logic
- [x] No seed/demo/live-evidence fixtures
- [x] Docker instructions documented in README
- [x] Evaluator quickstart documented in README
