# Architecture — Devin Maintenance Autopilot

## One-line mental model

> **Detect approved work → package context → start a Devin session → track lifecycle → report outcomes.**
>
> The app never knows *how* to fix the target repo. **Devin is the remediation engine.**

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
              │  GET /metrics  ◄─────────────── leadership observability   │
              └────────────────────────────────────────────────────────────┘
                                          │
                                   ┌──────▼───────┐
                                   │  SQLite DB   │  Task lifecycle records
                                   └──────────────┘
```

## Request lifecycle

1. **Trigger.** A real GitHub webhook (`POST /events/github`) or the local
   simulation endpoint (`POST /simulate/issue`) delivers an issue event.
2. **Verify.** Webhook payloads are HMAC-verified against `GITHUB_WEBHOOK_SECRET`.
3. **Eligibility.** `eligibility.py` accepts only issues (not PRs) with action in
   `{opened, labeled, reopened}` that carry the `devin-ready` label.
4. **Dedupe.** `services.py` refuses to start a second session for an issue that
   already has an active or completed task.
5. **Package + dispatch.** `prompt.py` renders the standard instruction template;
   `devin_client.py` calls `POST /v3/organizations/{org}/sessions`.
6. **Persist.** A `Task` row is written to SQLite (`models.py`) with status
   `started` and the Devin session id/url.
7. **Announce.** `github_client.py` posts a comment on the issue (best-effort).
8. **Reconcile.** `POST /tasks/{id}/refresh` polls the session, maps Devin status
   → task status, captures the PR url, and posts status/PR comments (deduped).
9. **Report.** `GET /tasks` and `GET /metrics` expose state for humans/dashboards.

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
| `app/main.py`       | FastAPI routes + dependency wiring                        |
| `app/config.py`     | `pydantic-settings` configuration                         |
| `app/models.py`     | `Task` SQLModel + lifecycle enums                         |
| `app/database.py`   | Engine/session helpers                                    |
| `app/schemas.py`    | Request/response + GitHub payload models                  |
| `app/eligibility.py`| Pure eligibility rules                                    |
| `app/prompt.py`     | Devin prompt template (the only "instructions" we own)    |
| `app/devin_client.py`| Devin v3 API client + status mapping + simulation        |
| `app/github_client.py`| Issue comment client (best-effort)                      |
| `app/services.py`   | Orchestration: event → task → session → reconcile         |
| `app/metrics.py`    | Aggregate tasks into leadership metrics                   |
| `app/webhook.py`    | HMAC signature verification                               |
