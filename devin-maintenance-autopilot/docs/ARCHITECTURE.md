# Architecture — Autonomous Maintenance Control Plane

## One-line mental model

> **Detect → triage (policy) → plan (verification) → dispatch (Devin) → track → evidence → report.**
>
> The app never knows *how* to fix the target repo. **Devin is the execution engine.**
> The app decides *what is safe*, dispatches, and *proves it worked*.

## Component diagram

```
                          ┌──────────────────────────────────────────────┐
                          │              GitHub (Superset fork)           │
                          │  issue opened / labeled `devin-ready`         │
                          └───────────────┬──────────────────────────────┘
                                          │ webhook (issues event)
                                          │  X-Hub-Signature-256
              ┌───────────────────────────▼─────────────────────────────┐
              │              Devin Maintenance Autopilot (FastAPI)        │
              │                                                            │
              │  POST /events/github ──┐        POST /simulate/issue ──┐   │
              │  POST /sync/github ────┤ (bulk import from GitHub API)     │
              │                        ▼                               ▼   │
              │                 ┌──────────────┐  eligibility (devin-ready,│
              │                 │  services.py │  not a PR, dedupe)        │
              │                 └──────┬───────┘                          │
              │        build prompt    │   persist Task (SQLite)          │
              │                        ▼                                  │
              │                 ┌──────────────┐   POST /v3/.../sessions  │
              │                 │ devin_client │ ───────────────────────► │  Devin v3 API
              │                 └──────┬───────┘ ◄─────────────────────── │  (creates session,
              │                        │            GET  /v3/.../sessions  │   runs autonomously)
              │     best-effort        ▼                                  │
              │  ┌──────────────┐  comment on issue (start/status/PR)     │
              │  │ github_client│ ───────────────────────────────────────►  GitHub Issues API
              │  └──────────────┘                                         │
              │                                                            │
              │  GET /tasks   GET /tasks/{id}   POST /tasks/{id}/refresh   │
              │  GET /metrics   GET /report   GET /dashboard               │
              │  ◄─────────────────────────── leadership observability      │
              └────────────────────────────────────────────────────────────┘
                                          │
                                   ┌──────▼───────┐
                                   │  SQLite DB   │  Task lifecycle records
                                   └──────────────┘
```

## Request lifecycle

1. **Trigger.** A real GitHub webhook (`POST /events/github`), the local
   simulation endpoint (`POST /simulate/issue`), or a bulk sync
   (`POST /sync/github`) delivers issue events.
2. **Verify.** Webhook payloads are HMAC-verified against `GITHUB_WEBHOOK_SECRET`.
3. **Eligibility.** `eligibility.py` accepts only issues (not PRs) with action in
   `{opened, labeled, reopened}` that carry the `devin-ready` label.
4. **Dedupe.** `services.py` refuses to start a second session for an issue that
   already has an active or completed task.
5. **Policy triage.** `policy.py` scores the issue (0–100) using labels, keywords,
   body structure, and vagueness. Decision: `AUTO_FIX`, `NEEDS_HUMAN_APPROVAL`, or
   `REJECT_TOO_RISKY`. Reasons and policy version are stored on the task.
6. **Verification plan.** `verification.py` generates a task-specific checklist of
   expected outcomes (e.g., "Confirm docs changed, no code changed").
7. **Package + dispatch.** For `AUTO_FIX`: `prompt.py` renders the template;
   `devin_client.py` calls `POST /v3/organizations/{org}/sessions`. For
   `NEEDS_HUMAN`: task is paused. For `REJECT`: task is marked unsafe.
8. **Persist.** A `Task` row is written to SQLite with status, triage data,
   verification plan, and the Devin session id/url.
9. **Announce.** `github_client.py` posts a comment with risk score and decision.
10. **Reconcile.** `POST /tasks/{id}/refresh` polls the session, maps status,
    captures PR url, builds post-run evidence, and posts comments.
11. **Report.** `GET /report` returns a leadership report. `GET /dashboard`
    renders an HTML dashboard with metrics, work table, and an **Activity &
    Evidence Timeline** that surfaces the full automation lifecycle (sync
    results, policy decisions, Devin sessions, PR outcomes, evidence captured,
    held tasks) — all sourced from task/sync records in the DB, with zero
    hardcoded artifacts.  `GET /metrics` returns operational aggregates.

## Observability model

```
GitHub sync (POST /sync/github)
         │
         ▼
  ┌──────────────┐       ┌───────────────────────┐
  │  App DB       │──────►│  GET /dashboard        │
  │  Task records │       │  • Metric cards        │
  │  + evidence   │       │  • Pipeline strip      │
  │  + triage     │       │  • Work table          │
  │  + PR/session │       │  • Activity timeline   │
  └───────┬──────┘       └───────────────────────┘
          │               ┌───────────────────────┐
          └──────────────►│  GET /report (JSON)    │
                          │  Aggregate + per-task  │
                          └───────────────────────┘
```

The dashboard is the primary evaluator surface.  Everything an engineering
leader needs — sync status, policy decisions, Devin execution, PR outcomes,
evidence records, and safety-gate proof — is visible through `/dashboard`
without terminal access.  No seed data or hardcoded URLs exist.

## Status mapping

| Devin `status_enum` / `status` | Task status   |
|--------------------------------|---------------|
| working / running / resumed    | `in_progress` |
| blocked / suspend_requested    | `needs_human` |
| finished (any) / stopped       | `completed`   |
| expired / error (no PR)        | `failed`      |
| expired / error (**with** PR)  | `completed`   |
| (created)                      | `started`     |
| (accepted, pre-dispatch)       | `queued`      |

## Design principles

- **No remediation logic in the app.** Swapping Superset for any other repo needs
  zero code changes — only `TARGET_REPO_FULL_NAME`.
- **Best-effort observability.** GitHub/Devin outages degrade gracefully: comment
  failures never break orchestration; API errors mark tasks `failed` with context.
- **Idempotency / no duplicate work.** Dedupe key is `(repo_full_name, issue_number)`.
- **Safe by default.** With no `DEVIN_API_KEY`, the app runs in simulation mode so
  the entire pipeline (and CI) works with zero credits. Optional `DEVIN_MAX_ACU_LIMIT`
  caps spend per real session.

## Module map

| File                | Responsibility                                            |
|---------------------|-----------------------------------------------------------|
| `app/main.py`       | FastAPI routes + dependency wiring + Jinja2 dashboard     |
| `app/config.py`     | `pydantic-settings` configuration                         |
| `app/models.py`     | `Task` SQLModel + lifecycle enums + triage/evidence fields|
| `app/database.py`   | Engine/session helpers                                    |
| `app/schemas.py`    | Request/response + GitHub payload + TaskEvidence/ReportOut|
| `app/eligibility.py`| Pure eligibility rules                                    |
| `app/policy.py`     | Deterministic triage: risk scoring + AUTO_FIX / NEEDS_HUMAN / REJECT |
| `app/verification.py`| Verification plan generator per task type                |
| `app/report.py`     | Leadership report builder (aggregates + per-task evidence)|
| `app/prompt.py`     | Devin prompt template (the only "instructions" we own)    |
| `app/devin_client.py`| Devin v3 API client + status mapping + simulation        |
| `app/github_client.py`| Issue comment client (best-effort)                      |
| `app/services.py`   | Orchestration: event → triage → verify → dispatch → evidence |
| `app/metrics.py`    | Aggregate tasks into operational metrics                  |
| `app/github_sync.py`| GitHub API sync: fetch issues/PRs, map, triage, upsert   |
| `app/webhook.py`    | HMAC signature verification                               |
| `app/templates/dashboard.html` | Jinja2 leadership dashboard template        |
