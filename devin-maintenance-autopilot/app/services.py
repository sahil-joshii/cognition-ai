"""Orchestration: turn eligible issues into tracked Devin sessions.

This module is the heart of the autopilot. It contains lifecycle/orchestration
logic only — never any knowledge of how to *fix* the target repository. Devin is
the remediation engine.
"""

from __future__ import annotations

import json
import logging

from sqlmodel import Session, select

from .config import Settings
from .devin_client import DevinClient, DevinError, map_status
from .eligibility import check_issue_event
from .github_client import GitHubClient
from .models import ACTIVE_STATUSES, Task, TaskStatus, utcnow
from .policy import TriageDecision, triage
from .prompt import build_prompt
from .schemas import EventResult, GitHubIssueEvent
from .verification import generate_verification_plan

logger = logging.getLogger(__name__)


# --- comment templates (observability) ---
def _started_comment(task: Task, settings: Settings) -> str:
    sim = " _(simulation mode — no real Devin session was created)_" if task.simulated else ""
    risk = f"\n- Risk: `{task.risk_level}` (score {task.risk_score})" if task.risk_score is not None else ""
    decision = f"\n- Triage: `{task.triage_decision}`" if task.triage_decision else ""
    return (
        f"🤖 **Devin Maintenance Autopilot** picked up this issue.{sim}\n\n"
        f"- Task ID: `{task.id}`\n"
        f"- Status: `{task.status.value}`\n"
        f"- Devin session: {task.devin_session_url}"
        f"{risk}{decision}\n\n"
        f"Devin will investigate, make the smallest safe change, run relevant "
        f"checks, and open a PR referencing #{task.issue_number}."
    )


def _status_comment(task: Task) -> str:
    return (
        f"🔄 **Autopilot update** — task `{task.id}` is now `{task.status.value}`.\n\n"
        f"Devin session: {task.devin_session_url}"
    )


def _pr_comment(task: Task) -> str:
    return (
        f"✅ **Devin opened a pull request** for this issue:\n\n{task.pr_url}\n\n"
        f"Task `{task.id}` status: `{task.status.value}`."
    )


def _find_active_task(
    db: Session, repo_full_name: str, issue_number: int
) -> Task | None:
    rows = db.exec(
        select(Task)
        .where(Task.repo_full_name == repo_full_name)
        .where(Task.issue_number == issue_number)
    ).all()
    for task in rows:
        if task.status in ACTIVE_STATUSES or task.status == TaskStatus.completed:
            return task
    return None


def handle_issue_event(
    db: Session,
    event: GitHubIssueEvent,
    settings: Settings,
    devin: DevinClient,
    github: GitHubClient,
) -> EventResult:
    """Evaluate an issue event and, if eligible, triage + start a Devin session."""
    repo_full_name = (
        event.repository.full_name
        if event.repository
        else settings.target_repo_full_name
    )
    if not repo_full_name:
        return EventResult(accepted=False, reason="no repository in payload or config")

    eligibility = check_issue_event(event, settings.required_label)
    if not eligibility.eligible:
        return EventResult(accepted=False, reason=eligibility.reason)

    # Dedupe: never start two Devin sessions for the same issue.
    existing = _find_active_task(db, repo_full_name, event.issue.number)
    if existing is not None:
        return EventResult(
            accepted=False,
            reason=f"duplicate: task {existing.id} already exists for this issue",
            task_id=existing.id,
            status=existing.status,
            devin_session_url=existing.devin_session_url,
        )

    # --- Policy triage ---
    label_names = [l.name for l in event.issue.labels]
    result = triage(
        title=event.issue.title,
        body=event.issue.body or "",
        labels=label_names,
    )

    # --- Verification plan ---
    v_plan = generate_verification_plan(
        labels=label_names,
        title=event.issue.title,
        body=event.issue.body or "",
        issue_number=event.issue.number,
    )

    task = Task(
        repo_full_name=repo_full_name,
        issue_number=event.issue.number,
        issue_title=event.issue.title,
        issue_body=event.issue.body or "",
        issue_url=event.issue.html_url,
        status=TaskStatus.queued,
        simulated=devin.simulate,
        risk_score=result.risk_score,
        risk_level=result.risk_level.value,
        triage_decision=result.decision.value,
        triage_reason=json.dumps(result.reasons),
        policy_version=result.policy_version,
        verification_plan=json.dumps(v_plan),
        issue_labels=json.dumps(label_names),
    )
    db.add(task)
    db.commit()
    db.refresh(task)

    # If policy rejects, stop here.
    if result.decision == TriageDecision.REJECT_TOO_RISKY:
        task.status = TaskStatus.needs_human
        task.error = "Policy rejected: too risky for autonomous execution"
        task.updated_at = utcnow()
        db.add(task)
        db.commit()
        db.refresh(task)
        return EventResult(
            accepted=True,
            reason=f"triaged as {result.decision.value}: {'; '.join(result.reasons)}",
            task_id=task.id,
            status=task.status,
            triage_decision=result.decision.value,
            risk_score=result.risk_score,
            risk_level=result.risk_level.value,
        )

    # If NEEDS_HUMAN_APPROVAL, still create the task but mark needs_human
    # so a reviewer can manually approve / override.
    if result.decision == TriageDecision.NEEDS_HUMAN_APPROVAL:
        task.status = TaskStatus.needs_human
        task.updated_at = utcnow()
        db.add(task)
        db.commit()
        db.refresh(task)
        return EventResult(
            accepted=True,
            reason=f"triaged as {result.decision.value}: awaiting human approval",
            task_id=task.id,
            status=task.status,
            triage_decision=result.decision.value,
            risk_score=result.risk_score,
            risk_level=result.risk_level.value,
        )

    # AUTO_FIX: proceed to create a Devin session.
    return _start_session(db, task, settings, devin, github, result)


def _start_session(
    db: Session,
    task: Task,
    settings: Settings,
    devin: DevinClient,
    github: GitHubClient,
    triage_result=None,
) -> EventResult:
    prompt = build_prompt(
        repo_full_name=task.repo_full_name,
        issue_number=task.issue_number,
        issue_title=task.issue_title,
        issue_body=task.issue_body,
    )
    try:
        result = devin.create_session(
            prompt,
            tags=["maintenance-autopilot", f"issue-{task.issue_number}"],
        )
    except DevinError as exc:
        task.status = TaskStatus.failed
        task.error = str(exc)
        task.updated_at = utcnow()
        db.add(task)
        db.commit()
        db.refresh(task)
        logger.error("Failed to create Devin session for task %s: %s", task.id, exc)
        return EventResult(
            accepted=True,
            reason=f"task created but Devin session failed: {exc}",
            task_id=task.id,
            status=task.status,
        )

    task.devin_session_id = result.session_id
    task.devin_session_url = result.url
    task.status = TaskStatus.started
    task.started_at = utcnow()
    task.updated_at = utcnow()
    db.add(task)
    db.commit()
    db.refresh(task)

    # Best-effort: announce on the issue thread.
    if github.post_issue_comment(
        task.repo_full_name, task.issue_number, _started_comment(task, settings)
    ):
        task.started_comment_posted = True
        task.last_commented_status = task.status.value
        db.add(task)
        db.commit()
        db.refresh(task)

    return EventResult(
        accepted=True,
        reason="devin session started",
        task_id=task.id,
        status=task.status,
        devin_session_url=task.devin_session_url,
        triage_decision=task.triage_decision,
        risk_score=task.risk_score,
        risk_level=task.risk_level,
    )


def refresh_task(
    db: Session,
    task: Task,
    settings: Settings,
    devin: DevinClient,
    github: GitHubClient,
) -> Task:
    """Poll the Devin session for a task and reconcile its status + comments."""
    if not task.devin_session_id:
        return task

    try:
        detail = devin.get_session(task.devin_session_id)
    except DevinError as exc:
        logger.warning("refresh_task: get_session failed for %s: %s", task.id, exc)
        task.error = str(exc)
        task.updated_at = utcnow()
        db.add(task)
        db.commit()
        db.refresh(task)
        return task

    has_pr = bool(detail.pr_url)
    new_status = map_status(detail.status, detail.status_enum, has_pr)

    status_changed = new_status != task.status
    task.status = new_status
    if detail.pr_url and not task.pr_url:
        task.pr_url = detail.pr_url
    if new_status in {TaskStatus.completed, TaskStatus.failed} and not task.completed_at:
        task.completed_at = utcnow()

    # Build post-run evidence once settled.
    if new_status in {TaskStatus.completed, TaskStatus.failed} and not task.evidence:
        evidence = _build_evidence(task)
        task.evidence = json.dumps(evidence)

    task.updated_at = utcnow()
    db.add(task)
    db.commit()
    db.refresh(task)

    # Observability comments (deduped).
    if (
        task.pr_url
        and not task.pr_comment_posted
        and github.post_issue_comment(
            task.repo_full_name, task.issue_number, _pr_comment(task)
        )
    ):
        task.pr_comment_posted = True
        db.add(task)
        db.commit()
        db.refresh(task)

    if (
        status_changed
        and task.last_commented_status != task.status.value
        and github.post_issue_comment(
            task.repo_full_name, task.issue_number, _status_comment(task)
        )
    ):
        task.last_commented_status = task.status.value
        db.add(task)
        db.commit()
        db.refresh(task)

    return task


def _build_evidence(task: Task) -> dict:
    """Construct post-run evidence from what we know."""
    is_docs = False
    labels = json.loads(task.issue_labels) if task.issue_labels else []
    lower_labels = {l.lower() for l in labels}
    lower_title = task.issue_title.lower()
    is_docs = bool(
        lower_labels & {"documentation", "docs", "readme"}
        or "contributing" in lower_title
        or "readme" in lower_title
    )

    outcome = "review-ready PR" if task.pr_url else "completed (no PR detected)"
    if task.status == TaskStatus.failed:
        outcome = "failed"

    return {
        "issue_url": task.issue_url,
        "devin_session_url": task.devin_session_url,
        "pr_url": task.pr_url,
        "files_changed": "documentation files" if is_docs else "unknown (check PR diff)",
        "code_files_changed": "none" if is_docs else "check PR diff",
        "tests_checks": (
            "docs-only change; markdown validation"
            if is_docs
            else "see PR description for tests run"
        ),
        "outcome": outcome,
        "risk": task.risk_level or "unknown",
    }
