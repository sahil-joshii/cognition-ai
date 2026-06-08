"""Database models and lifecycle enums for maintenance tasks."""

from __future__ import annotations

import enum
import json
from datetime import datetime, timezone

from sqlmodel import Field, SQLModel


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class TaskStatus(str, enum.Enum):
    """Lifecycle of a single maintenance task.

    queued       -> eligible issue accepted, not yet handed to Devin
    started      -> Devin session created
    in_progress  -> Devin is actively working
    completed    -> Devin finished and (ideally) produced a PR / report
    failed       -> Devin session errored or expired without a result
    needs_human  -> Devin is blocked / asked for human input
    """

    queued = "queued"
    started = "started"
    in_progress = "in_progress"
    completed = "completed"
    failed = "failed"
    needs_human = "needs_human"


# Statuses that are settled (no further Devin work expected).
TERMINAL_STATUSES = {TaskStatus.completed, TaskStatus.failed}

# Statuses for which a duplicate trigger should be ignored (work already live).
ACTIVE_STATUSES = {
    TaskStatus.queued,
    TaskStatus.started,
    TaskStatus.in_progress,
    TaskStatus.needs_human,
}


class Task(SQLModel, table=True):
    """One maintenance task = one GitHub issue handed to Devin."""

    id: int | None = Field(default=None, primary_key=True)

    # Source issue
    repo_full_name: str = Field(index=True)
    issue_number: int = Field(index=True)
    issue_title: str = ""
    issue_body: str = ""
    issue_url: str = ""

    # Lifecycle
    status: TaskStatus = Field(default=TaskStatus.queued, index=True)
    error: str | None = None

    # Devin linkage
    devin_session_id: str | None = Field(default=None, index=True)
    devin_session_url: str | None = None
    pr_url: str | None = None

    # Whether this task ran in simulation (no real Devin session).
    simulated: bool = False

    # Policy triage (populated before session dispatch).
    risk_score: int | None = None
    risk_level: str | None = None
    triage_decision: str | None = None
    triage_reason: str | None = None  # JSON list of reasons
    policy_version: str | None = None

    # Verification plan (JSON list of checklist items).
    verification_plan: str | None = None  # JSON

    # Post-run evidence (JSON dict).
    evidence: str | None = None  # JSON

    # Issue labels snapshot.
    issue_labels: str | None = None  # JSON list

    # Comment dedupe: remember what we've already announced on the issue.
    last_commented_status: str | None = None
    started_comment_posted: bool = False
    pr_comment_posted: bool = False

    # Timestamps
    created_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow)
    started_at: datetime | None = None
    completed_at: datetime | None = None
