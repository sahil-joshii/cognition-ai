"""Build leadership report from task records."""

from __future__ import annotations

import json

from sqlmodel import Session, select

from .models import Task, TaskStatus
from .policy import TriageDecision
from .schemas import ReportOut, TaskEvidence

# Conservative estimate: a typical small maintenance task would take a human
# ~30 minutes including context-switch overhead.
ESTIMATED_MINUTES_PER_TASK = 30


def _parse_json_list(raw: str | None) -> list | None:
    if not raw:
        return None
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return None


def _parse_json_dict(raw: str | None) -> dict | None:
    if not raw:
        return None
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return None


def _outcome(task: Task) -> str | None:
    if task.status == TaskStatus.completed:
        return "review-ready PR" if task.pr_url else "completed"
    if task.status == TaskStatus.failed:
        return "failed"
    if task.status == TaskStatus.needs_human:
        return "awaiting human review"
    if task.status in {TaskStatus.started, TaskStatus.in_progress}:
        return "in progress"
    return None


def build_report(db: Session) -> ReportOut:
    tasks: list[Task] = list(db.exec(select(Task).order_by(Task.created_at)).all())

    issues_triaged = len(tasks)
    auto_approved = sum(
        1 for t in tasks if t.triage_decision == TriageDecision.AUTO_FIX.value
    )
    human_approved_preflight = sum(
        1
        for t in tasks
        if t.triage_decision
        == TriageDecision.HUMAN_APPROVED_AFTER_PREFLIGHT.value
    )
    needs_human = sum(
        1
        for t in tasks
        if t.triage_decision == TriageDecision.NEEDS_HUMAN_APPROVAL.value
    )
    rejected = sum(
        1 for t in tasks if t.triage_decision == TriageDecision.REJECT_TOO_RISKY.value
    )
    sessions_started = sum(1 for t in tasks if t.devin_session_id)
    prs_opened = sum(1 for t in tasks if t.pr_url)
    completed = sum(1 for t in tasks if t.status == TaskStatus.completed)
    failed = sum(1 for t in tasks if t.status == TaskStatus.failed)
    settled = completed + failed
    success_rate = round(completed / settled, 4) if settled else 0.0
    estimated_saved = completed * ESTIMATED_MINUTES_PER_TASK

    high_risk_auto = sum(
        1
        for t in tasks
        if (t.risk_score or 0) > 55
        and t.triage_decision == TriageDecision.AUTO_FIX.value
    )

    task_evidence = [
        TaskEvidence(
            task_id=t.id,
            issue_url=t.issue_url,
            issue_title=t.issue_title,
            risk_score=t.risk_score,
            risk_level=t.risk_level,
            triage_decision=t.triage_decision,
            triage_reason=_parse_json_list(t.triage_reason),
            verification_plan=_parse_json_list(t.verification_plan),
            devin_session_url=t.devin_session_url,
            pr_url=t.pr_url,
            status=t.status.value,
            outcome=_outcome(t),
            evidence=_parse_json_dict(t.evidence),
            policy_version=t.policy_version,
        )
        for t in tasks
    ]

    return ReportOut(
        issues_triaged=issues_triaged,
        auto_approved=auto_approved,
        human_approved_after_preflight=human_approved_preflight,
        needs_human=needs_human,
        rejected=rejected,
        sessions_started=sessions_started,
        prs_opened=prs_opened,
        success_rate=success_rate,
        estimated_engineer_minutes_saved=estimated_saved,
        high_risk_autonomous_changes=high_risk_auto,
        tasks=task_evidence,
    )
