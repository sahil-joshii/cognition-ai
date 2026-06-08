# 5-Minute Loom Script — Autonomous Maintenance Control Plane

Structure: **What → How → Why → When.** Emphasis throughout: *Devin is the
execution engine; this app is the policy, orchestration & observability layer.*

---

## 0:00–0:45 — WHAT (the problem & the product)

**[Show: README "Problem" + "Solution" sections]**

> "Every engineering team carries a backlog of low-risk maintenance: docs drift,
> missing tests, tiny config cleanups. It's never worth a sprint, so it rots.
>
> **Devin Maintenance Autopilot** is an **Autonomous Maintenance Control Plane.**
> It triages GitHub issues with deterministic policy, dispatches safe ones to
> Devin, tracks every task's lifecycle, generates verification plans, captures
> post-run evidence, and gives leaders a dashboard answering:
> *Is autonomous engineering safe, measurable, and working?*
>
> My app is the policy + orchestration layer. **Devin is the main character.**"

---

## 0:45–2:15 — HOW (the event-driven flow, live)

**[Show: [sahil-joshii/superset#2](https://github.com/sahil-joshii/superset/issues/2) with `devin-ready` label]**

> "A maintainer labels an issue `devin-ready`. That's the only human gate.
> Watch what happens."

1. Show [issue #2](https://github.com/sahil-joshii/superset/issues/2)
   labeled `devin-ready` — "Document the pre-commit install step."

2. Show the simulation endpoint firing:
   ```bash
   curl -X POST localhost:8000/simulate/issue \
     -H 'Content-Type: application/json' \
     -d @sample_payloads/simulate_issue.json
   ```
   > Response: `{"accepted": true, "status": "started", "triage_decision": "AUTO_FIX", "risk_score": 0}`

3. Narrate what the app did:
   > "It checked eligibility, then ran **policy triage** — a deterministic scorer
   > that checks labels, keywords, body structure, and vagueness. This docs issue
   > scored **0 risk** and was classified **AUTO_FIX** — safe to dispatch.
   >
   > Then it generated a **verification plan**: 'Confirm docs changed, no code
   > changed, PR references issue, markdown renders.'
   >
   > Then it packaged the context, called the **Devin v3 API**, and stored the task.
   > The app contains **no logic about how to fix Superset**."

4. Open the real Devin session:
   [https://app.devin.ai/sessions/7afab35ce90f440681eb7a304456ccfb](https://app.devin.ai/sessions/7afab35ce90f440681eb7a304456ccfb)
   > "**This is the main character.** Devin read the issue, found the gap,
   > created a branch, made the edit, and opened a pull request."

5. Show the auto-posted comment on
   [issue #2](https://github.com/sahil-joshii/superset/issues/2):
   > "The app announced that Devin picked up the issue with risk score
   > and triage decision — anyone watching sees it in real time."

6. **(Second live session — tests)** Show [issue #3](https://github.com/sahil-joshii/superset/issues/3)
   and [PR #6](https://github.com/sahil-joshii/superset/pull/6):
   > "Second session — unit tests for a pure utility function. Same pipeline:
   > preflight triage → AUTO_FIX → Devin session → clean test-only PR. 5 tests,
   > 0.64s, zero production code changes.
   > [Session](https://app.devin.ai/sessions/767e3ba32a4f4583a8b507f633d18bd6)."

7. **(Third live session — security scanner)** Show [issue #7](https://github.com/sahil-joshii/superset/issues/7)
   and [PR #8](https://github.com/sahil-joshii/superset/pull/8):
   > "Third session — scanner-driven security remediation. `pip-audit` found 5 CVEs
   > in PyJWT 2.12.0. The control plane dispatched Devin. Devin bumped one version
   > pin: `pyjwt==2.12.0` → `pyjwt==2.13.0`. One file, one line. pip-audit now
   > shows clean. [Session](https://app.devin.ai/sessions/ce28192fa3c7485da3613b3cf1f82cae).
   > Three different issue types — docs, tests, security — all flowing through the
   > same pipeline."

---

## 2:15–3:30 — HOW (tracking, evidence & leadership report)

**[Show: terminal + browser side-by-side]**

1. `GET /tasks/1` → the lifecycle record with triage data + evidence:
   ```bash
   curl localhost:8000/tasks/1 | python3 -m json.tool
   ```
   > "Notice the `triage_decision`, `risk_score`, `verification_plan`, and
   > `evidence` fields — all generated automatically."

2. Open **[PR #5](https://github.com/sahil-joshii/superset/pull/5)** —
   Devin's pull request for issue #2:
   > "Devin created this PR autonomously. It references #2, documents
   > risk level, tests run — exactly what the prompt template asked for."

3. `GET /report` → leadership report:
   ```bash
   curl localhost:8000/report | python3 -m json.tool
   ```
   > "`issues_triaged: 4, auto_approved: 3, needs_human: 1, success_rate: 1.0,
   > sessions_started: 3, prs_opened: 3, estimated_engineer_minutes_saved: 45.`
   > Per-task evidence with risk scores, triage reasons, verification plans,
   > and outcome. Four lanes: docs, tests, security, needs_human."

4. **[Show: `GET /dashboard` in browser]**
   Open `localhost:8000/dashboard` — the leadership dashboard:
   > "Summary cards: issues triaged, auto-approved, needs human, sessions
   > started, PRs opened, estimated minutes saved, high-risk auto changes.
   > Task table with risk badges, triage decisions, session + PR links,
   > and evidence. This is what a VP of Engineering wants to see."

5. **(Bonus)** Show the
   [Maintenance Issue Remediation playbook](https://app.devin.ai/settings/playbooks/c102e1ae05b54e50af11b67fb4628c0e).

---

## 3:30–4:30 — WHY (why this design, why it's safe)

> "Why is Devin the right primitive? Because the hard part — *actually fixing
> code safely* — is exactly what Devin does. My app owns only the boring,
> durable parts: **policy, lifecycle, and evidence.**
>
> The key insight: **the unlock is not autonomous coding by itself; the unlock
> is making autonomous coding safe, measurable, and repeatable.**
>
> Policy triage ensures nothing risky runs without human approval.
> Verification plans set clear expectations before Devin starts.
> Post-run evidence proves what happened. The dashboard and report
> give leadership the confidence to expand scope.
>
> Change `TARGET_REPO_FULL_NAME` and it works on any repo."

---

## 4:30–5:00 — WHEN (triggers, safety, what's next)

> "*When* does it run? On approved issues — via real GitHub webhook in production,
> or the simulation endpoint for reliable demos.
>
> Safety rails: **deterministic policy triage** (no LLM, fully auditable),
> label-gated, deduplicated, HMAC-verified, ACU-capped. When Devin encounters
> something ambiguous or unsafe, the task moves to `needs_human` — the app
> surfaces that for review rather than letting Devin guess.
>
> What's next? Background polling, Slack digests of `/report`, and a Devin
> schedule that sweeps stale `devin-ready` issues nightly."

---

### One-liner to close

> "**Autonomous Maintenance Control Plane:** GitHub intake, policy-driven triage,
> Devin execution, orchestration, observability, evidence-based leadership reporting.
> My app decides *what* should happen and proves *that* it happened.
> **Devin does the engineering.**"
