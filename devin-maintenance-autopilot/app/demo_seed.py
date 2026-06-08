"""Demo seed: load the live artifacts produced during the take-home.

This module inserts the four real task records (with real session URLs, PR URLs,
and evidence) into the database so the dashboard can be viewed reproducibly
without re-running paid Devin sessions.

Usage:
    python -m app.demo_seed          # seed and exit
    python -m app.demo_seed --check  # print current task count and exit

The seed is idempotent: it skips insertion if tasks for the same
(repo, issue_number) already exist.

Production path: webhook / simulation / API creates and updates tasks.
Demo path: this module loads previously produced live evidence.
"""

from __future__ import annotations

import json
import sys

from sqlmodel import Session, select

from .database import engine, init_db
from .models import Task, TaskStatus
from .policy import POLICY_VERSION, TriageDecision

REPO = "sahil-joshii/superset"

# The four live task records produced during the take-home project.
LIVE_TASKS: list[dict] = [
    {
        "issue_number": 2,
        "issue_title": "Document pre-commit install step in CONTRIBUTING",
        "issue_url": "https://github.com/sahil-joshii/superset/issues/2",
        "issue_body": (
            "## Definition of done\n"
            "CONTRIBUTING.md updated with pre-commit install instructions.\n"
            "## Risk level\nVery low.\n"
            "## Expected outcome\nNew developers can set up pre-commit hooks.\n"
            "## Suggested files\nCONTRIBUTING.md"
        ),
        "status": TaskStatus.completed,
        "devin_session_id": "7afab35ce90f440681eb7a304456ccfb",
        "devin_session_url": (
            "https://app.devin.ai/sessions/7afab35ce90f440681eb7a304456ccfb"
        ),
        "pr_url": "https://github.com/sahil-joshii/superset/pull/5",
        "risk_score": 0,
        "risk_level": "very_low",
        "triage_decision": TriageDecision.AUTO_FIX.value,
        "triage_reason": json.dumps([
            "label 'documentation' lowers risk (-15)",
            "'definition of done' present (-10)",
            "'expected outcome' present (-5)",
            "'suggested files' present (-8)",
            "'risk level' present (-5)",
        ]),
        "verification_plan": json.dumps([
            "Confirm documentation file(s) changed (e.g. CONTRIBUTING.md)",
            "Confirm no production code files changed",
            "Confirm PR description references issue #2",
            "Confirm markdown renders correctly (no broken links/formatting)",
        ]),
        "evidence": json.dumps({
            "files_changed": "CONTRIBUTING.md",
            "code_files_changed": "none",
            "tests_checks": "docs-only change; markdown validation",
            "outcome": "review-ready PR",
            "risk": "very_low",
        }),
        "issue_labels": json.dumps(["devin-ready", "documentation"]),
    },
    {
        "issue_number": 3,
        "issue_title": "Add unit tests for datetime_to_epoch",
        "issue_url": "https://github.com/sahil-joshii/superset/issues/3",
        "issue_body": (
            "## Definition of done\n"
            "New test file at tests/unit_tests/utils/dates_tests.py.\n"
            "## Risk level\nVery low.\n"
            "## Expected outcome\nAll tests pass. No production code changes.\n"
            "## Suggested files\ntests/unit_tests/utils/dates_tests.py"
        ),
        "status": TaskStatus.completed,
        "devin_session_id": "767e3ba32a4f4583a8b507f633d18bd6",
        "devin_session_url": (
            "https://app.devin.ai/sessions/767e3ba32a4f4583a8b507f633d18bd6"
        ),
        "pr_url": "https://github.com/sahil-joshii/superset/pull/6",
        "risk_score": 12,
        "risk_level": "very_low",
        "triage_decision": TriageDecision.AUTO_FIX.value,
        "triage_reason": json.dumps([
            "label 'testing' lowers risk (-5)",
            "'definition of done' present (-10)",
            "'expected outcome' present (-5)",
            "'suggested files' present (-8)",
            "'risk level' present (-5)",
        ]),
        "verification_plan": json.dumps([
            "Run the relevant unit test suite and confirm new tests pass",
            "Confirm no unrelated files changed",
            "Confirm new test covers at least happy path + one edge case",
            "Confirm PR description references issue #3",
            "Confirm no production behavior was modified",
        ]),
        "evidence": json.dumps({
            "files_changed": "tests/unit_tests/utils/dates_tests.py",
            "code_files_changed": "none",
            "tests_checks": "5 passed in 0.64s",
            "outcome": "review-ready PR",
            "risk": "very_low",
        }),
        "issue_labels": json.dumps(["devin-ready", "testing"]),
    },
    {
        "issue_number": 7,
        "issue_title": (
            "Security: Upgrade PyJWT to 2.13.0 to fix 5 known vulnerabilities"
        ),
        "issue_url": "https://github.com/sahil-joshii/superset/issues/7",
        "issue_body": (
            "## Problem\n"
            "pip-audit reports 5 CVEs in PyJWT 2.12.0: "
            "PYSEC-2026-175, PYSEC-2026-176, PYSEC-2026-177, "
            "PYSEC-2026-178, PYSEC-2026-179.\n"
            "## Definition of done\n"
            "pip-audit shows 0 PyJWT findings after bumping "
            "pyjwt==2.12.0 to pyjwt==2.13.0.\n"
            "## Risk level\nVery low — minor version bump.\n"
            "## Suggested files\nrequirements/base.txt"
        ),
        "status": TaskStatus.completed,
        "devin_session_id": "ce28192fa3c7485da3613b3cf1f82cae",
        "devin_session_url": (
            "https://app.devin.ai/sessions/ce28192fa3c7485da3613b3cf1f82cae"
        ),
        "pr_url": "https://github.com/sahil-joshii/superset/pull/8",
        "risk_score": 67,
        "risk_level": "high",
        "triage_decision": TriageDecision.HUMAN_APPROVED_AFTER_PREFLIGHT.value,
        "triage_reason": json.dumps([
            "Initial policy decision: REJECT_TOO_RISKY (score 67)",
            "label 'security' raises risk (+25)",
            "label 'dependency' raises risk (+10)",
            "high-risk keywords found: security (+10)",
            "Human approved after conservative preflight analysis",
            "Bounded scope: 1 file, 1 line, dependency pin only",
            "Verification: pip-audit returned 0 PyJWT findings",
        ]),
        "verification_plan": json.dumps([
            "Confirm only requirements/base.txt changed",
            "Confirm pyjwt version bumped from 2.12.0 to 2.13.0",
            "Run pip-audit and confirm 0 PyJWT findings remain",
            "Confirm no production code files changed",
            "Confirm PR references issue #7",
            "Confirm fixed CVEs: PYSEC-2026-175/176/177/178/179",
        ]),
        "evidence": json.dumps({
            "files_changed": "requirements/base.txt",
            "code_files_changed": "none",
            "tests_checks": (
                "pip-audit -r requirements/base.txt | grep -i pyjwt → 0 matches"
            ),
            "outcome": "review-ready PR",
            "risk": "high (initial), approved after preflight",
            "cves_fixed": (
                "PYSEC-2026-175, PYSEC-2026-176, PYSEC-2026-177, "
                "PYSEC-2026-178, PYSEC-2026-179"
            ),
            "change_summary": "pyjwt==2.12.0 → pyjwt==2.13.0",
        }),
        "issue_labels": json.dumps(["devin-ready", "security", "dependency"]),
    },
    {
        "issue_number": 4,
        "issue_title": (
            "Improve clarity of one user-facing error message or docstring"
        ),
        "issue_url": "https://github.com/sahil-joshii/superset/issues/4",
        "issue_body": "Make it better.",
        "status": TaskStatus.needs_human,
        "devin_session_id": None,
        "devin_session_url": None,
        "pr_url": None,
        "risk_score": 55,
        "risk_level": "moderate",
        "triage_decision": TriageDecision.NEEDS_HUMAN_APPROVAL.value,
        "triage_reason": json.dumps([
            "very short issue body (15 chars) (+15)",
            "No 'definition of done' section",
            "Ambiguous target — needs human clarification",
        ]),
        "verification_plan": json.dumps([
            "Require human clarification before autonomous execution",
            "Review issue #4 for sufficient specificity",
            "If Devin proceeded: verify change is minimal and narrowly scoped",
            "Confirm PR description states risk level and what was unclear",
        ]),
        "evidence": None,
        "issue_labels": json.dumps(["devin-ready"]),
    },
]


def seed(db: Session) -> list[Task]:
    """Insert live evidence tasks. Idempotent: skips existing records."""
    created: list[Task] = []
    for data in LIVE_TASKS:
        existing = db.exec(
            select(Task).where(
                Task.repo_full_name == REPO,
                Task.issue_number == data["issue_number"],
            )
        ).first()
        if existing:
            continue
        task = Task(
            repo_full_name=REPO,
            issue_number=data["issue_number"],
            issue_title=data["issue_title"],
            issue_url=data["issue_url"],
            issue_body=data["issue_body"],
            status=data["status"],
            devin_session_id=data["devin_session_id"],
            devin_session_url=data["devin_session_url"],
            pr_url=data["pr_url"],
            simulated=False,
            risk_score=data["risk_score"],
            risk_level=data["risk_level"],
            triage_decision=data["triage_decision"],
            triage_reason=data["triage_reason"],
            policy_version=POLICY_VERSION,
            verification_plan=data["verification_plan"],
            evidence=data["evidence"],
            issue_labels=data["issue_labels"],
        )
        db.add(task)
        created.append(task)
    db.commit()
    for t in created:
        db.refresh(t)
    return created


def main() -> None:
    """CLI entry point."""
    init_db()
    if "--check" in sys.argv:
        with Session(engine) as db:
            count = len(list(db.exec(select(Task)).all()))
        print(f"Tasks in database: {count}")
        return
    with Session(engine) as db:
        created = seed(db)
    if created:
        print(f"Seeded {len(created)} live evidence tasks:")
        for t in created:
            print(
                f"  #{t.issue_number} {t.issue_title[:50]} "
                f"→ {t.triage_decision} → {t.status.value}"
            )
    else:
        print("All live evidence tasks already exist (idempotent).")


if __name__ == "__main__":
    main()
