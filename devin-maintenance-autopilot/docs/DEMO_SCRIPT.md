# 5-Minute Loom Script — Devin Maintenance Autopilot

Structure: **What → How → Why → When.** Emphasis throughout: *Devin is the
execution engine; this app is the orchestration & observability layer.*

---

## 0:00–0:45 — WHAT (the problem & the product)

**[Show: README "Problem" section]**

> "Every engineering team carries a backlog of low-risk maintenance: docs drift,
> missing tests, tiny config cleanups. It's never worth a sprint, so it rots.
>
> **Devin Maintenance Autopilot** turns *approved* GitHub issues into autonomous
> Devin engineering sessions, tracks every task's lifecycle, and gives leaders a
> dashboard answering one question: *is autonomous engineering actually working?*
>
> My app is the orchestration and observability layer. **Devin is the main
> character** — the autonomous engineer that does the actual work."

---

## 0:45–2:15 — HOW (the event-driven flow, live)

**[Show: [sahil-joshii/superset#2](https://github.com/sahil-joshii/superset/issues/2) with `devin-ready` label]**

> "A maintainer labels an issue `devin-ready`. That's the only human gate.
> Watch what happens."

1. Show [issue #2](https://github.com/sahil-joshii/superset/issues/2)
   labeled `devin-ready` — "Document the pre-commit install step."

2. Show the simulation endpoint firing (or the real webhook arriving):
   ```bash
   curl -X POST localhost:8000/simulate/issue \
     -H 'Content-Type: application/json' \
     -d @sample_payloads/simulate_issue.json
   ```
   > Response: `{"accepted": true, "status": "started", "devin_session_url": "..."}`

3. Narrate what the app did — and didn't:
   > "It checked eligibility — is this an issue, not a PR? Does it have the
   > `devin-ready` label? Is there already an active task for this issue?
   > Then it packaged the issue into a standard prompt, called the **Devin v3
   > API** (`POST /v3/organizations/.../sessions`), and stored the task.
   >
   > Notice: the app contains **no logic about how to fix Superset**. It
   > doesn't know Python, doesn't know the codebase. It just dispatched Devin."

4. Open the real Devin session:
   [https://app.devin.ai/sessions/7afab35ce90f440681eb7a304456ccfb](https://app.devin.ai/sessions/7afab35ce90f440681eb7a304456ccfb)
   > "**This is the main character.** Devin read the issue, inspected
   > CONTRIBUTING.md, found the gap, created a branch, made the edit,
   > and opened a pull request."

5. Show the auto-posted comment on
   [issue #2](https://github.com/sahil-joshii/superset/issues/2):
   > "The app announced that Devin picked up the issue — anyone watching
   > the thread sees it in real time."

---

## 2:15–3:30 — HOW (tracking & outcomes)

**[Show: terminal + browser side-by-side]**

1. `GET /tasks` → the lifecycle record (status, session url, PR url):
   ```bash
   curl localhost:8000/tasks | python3 -m json.tool
   ```

2. `POST /tasks/1/refresh` → reconciles with Devin, captures the PR:
   ```bash
   curl -X POST localhost:8000/tasks/1/refresh | python3 -m json.tool
   ```
   > The task status moved to `completed`, and the PR url appeared.

3. Open **[PR #5](https://github.com/sahil-joshii/superset/pull/5)** —
   Devin's pull request for issue #2:
   > "Devin created this PR autonomously. It references issue #2, describes
   > what changed, documents what checks were run, and states the risk level.
   > This is exactly what the prompt template asked for."

4. **(Bonus)** Show the
   [Maintenance Issue Remediation playbook](https://app.devin.ai/settings/playbooks/c102e1ae05b54e50af11b67fb4628c0e)
   that was attached to the session — standardizing the workflow across
   every future maintenance task.

---

## 3:30–4:30 — WHY (why Devin, why this design)

**[Show: `GET /metrics`]**

```bash
curl localhost:8000/metrics | python3 -m json.tool
```

```json
{
  "total_tasks": 1,
  "completed": 1,
  "failed": 0,
  "needs_human": 0,
  "success_rate": 1.0,
  "open_prs": 1,
  "average_duration_minutes": 12
}
```

> "Why is Devin the right primitive? Because the hard part — *actually fixing
> code safely* — is exactly what Devin does. My app deliberately owns only the
> boring, durable parts: detection, dedupe, lifecycle, and reporting.
>
> That separation means this generalizes instantly: point `TARGET_REPO_FULL_NAME`
> at any repo and it works. No remediation code to maintain.
>
> This metrics endpoint is the leadership view: throughput, success rate, open
> PRs, time-to-complete — the evidence that autonomous engineering is working."

---

## 4:30–5:00 — WHEN (triggers, safety, what's next)

> "*When* does it run? On approved issues — via real GitHub webhook in production,
> or the simulation endpoint for reliable demos.
>
> Safety rails: every trigger is label-gated, deduplicated, and HMAC-verified.
> There's an optional ACU cap per session. And when Devin encounters something
> ambiguous or unsafe, it stops and the task moves to `needs_human` — the app
> surfaces that for review rather than letting Devin guess.
>
> What's next? Background polling so tasks refresh automatically, Slack digests
> of `/metrics` for weekly reporting, and a Devin schedule that sweeps stale
> `devin-ready` issues nightly."

---

### One-liner to close

> "My app decides *what* should happen and proves *that* it happened.
> **Devin does the engineering.**"
