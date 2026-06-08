# 5-Minute Demo Script — Devin Maintenance Autopilot

Structure: **What → How → Why → When.** Emphasis throughout: *Devin is the
execution engine; this app is the orchestration & observability layer.*

---

## 0:00–0:45 — WHAT (the problem & the product)

> "Every engineering team carries a backlog of low-risk maintenance: docs drift,
> missing tests, tiny config cleanups. It's never worth a sprint, so it rots.
>
> **Devin Maintenance Autopilot** turns *approved* GitHub issues into autonomous
> Devin engineering sessions, tracks every task's lifecycle, and gives leaders a
> dashboard answering one question: *is autonomous engineering actually working?*"

Show: the repo README's Problem/Solution section.

---

## 0:45–2:15 — HOW (the event-driven flow, live)

> "A maintainer labels an issue `devin-ready`. That's the only human gate."

1. Show the Superset fork issue labeled `devin-ready`.
2. Show the webhook hitting `POST /events/github` (or run the simulation):
   ```bash
   curl -X POST localhost:8000/simulate/issue \
     -H 'Content-Type: application/json' \
     -d @sample_payloads/simulate_issue.json
   ```
3. Narrate what the app did — and didn't:
   > "It checked eligibility, deduped, packaged the issue into a standard prompt,
   > and called the **Devin v3 API** to start a session. Notice: the app contains
   > **no logic about how to fix Superset**. It just dispatched Devin."
4. Open the returned Devin session URL. **This is the main character** — Devin
   branching, editing, running checks, opening a PR.
5. Show the auto-posted GitHub issue comment ("Devin picked up this issue").

---

## 2:15–3:30 — HOW (tracking & outcomes)

1. `GET /tasks` → the lifecycle record (status, session url, PR url).
2. `POST /tasks/{id}/refresh` → reconciles with Devin, captures the PR, comments.
3. Open the **Devin-created PR** referencing the issue (Summary / Tests / Risk).
4. (Bonus) Show the **"Maintenance Issue Remediation" playbook** that standardizes
   this workflow, and a **session-analysis** post-run report.

---

## 3:30–4:30 — WHY (why Devin, why this design)

> "Why is Devin the right primitive? Because the hard part — *actually fixing
> code safely* — is exactly what Devin does. My app deliberately owns only the
> boring, durable parts: detection, dedupe, lifecycle, and reporting.
>
> That separation means this generalizes instantly: point `TARGET_REPO_FULL_NAME`
> at any repo and it works. No remediation code to maintain."

Show: `GET /metrics`:
```json
{ "total_tasks": 3, "completed": 1, "needs_human": 1,
  "success_rate": 0.5, "open_prs": 1, "average_duration_minutes": 12 }
```
> "This is the leadership view: throughput, success rate, open PRs, and how long
> autonomous work takes — the evidence that this is working."

---

## 4:30–5:00 — WHEN (triggers, safety, what's next)

> "*When* does it run? On approved issues — via real webhook in production, or the
> simulation endpoint for reliable demos. Safety rails: label-gated, deduped,
> HMAC-verified webhooks, optional ACU caps, and a `needs_human` state when Devin
> says a task is unsafe or ambiguous.
>
> Next: auto-refresh via background polling, Slack digests of `/metrics`, and a
> Devin schedule that sweeps stale `devin-ready` issues nightly."

---

### One-liner to close
> "My app decides *what* should happen and proves *that* it happened. **Devin does
> the engineering.**"
