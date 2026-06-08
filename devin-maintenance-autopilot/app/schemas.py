"""Pydantic request/response schemas for the API surface."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from .models import TaskStatus


# --- GitHub webhook (only the fields we care about) ---
class GitHubLabel(BaseModel):
    name: str


class GitHubUser(BaseModel):
    login: str | None = None


class GitHubRepo(BaseModel):
    full_name: str


class GitHubIssue(BaseModel):
    number: int
    title: str = ""
    body: str | None = ""
    html_url: str = ""
    labels: list[GitHubLabel] = Field(default_factory=list)
    pull_request: dict | None = None


class GitHubIssueEvent(BaseModel):
    """Subset of the GitHub `issues` event payload."""

    action: str
    issue: GitHubIssue
    repository: GitHubRepo | None = None
    label: GitHubLabel | None = None


# --- Local simulation endpoint ---
class SimulateIssueRequest(BaseModel):
    """Minimal payload to simulate an eligible issue event for demos/tests."""

    issue_number: int
    issue_title: str
    issue_body: str = ""
    action: str = "labeled"
    labels: list[str] = Field(default_factory=lambda: ["devin-ready"])
    repo_full_name: str | None = None
    html_url: str | None = None


# --- Responses ---
class EventResult(BaseModel):
    accepted: bool
    reason: str
    task_id: int | None = None
    status: TaskStatus | None = None
    devin_session_url: str | None = None
    triage_decision: str | None = None
    risk_score: int | None = None
    risk_level: str | None = None


class TaskOut(BaseModel):
    id: int
    repo_full_name: str
    issue_number: int
    issue_title: str
    issue_url: str
    status: TaskStatus
    error: str | None
    devin_session_id: str | None
    devin_session_url: str | None
    pr_url: str | None
    simulated: bool
    # Triage
    risk_score: int | None = None
    risk_level: str | None = None
    triage_decision: str | None = None
    triage_reason: list[str] | None = None
    policy_version: str | None = None
    verification_plan: list[str] | None = None
    evidence: dict | None = None
    issue_labels: list[str] | None = None
    # Timestamps
    created_at: datetime
    updated_at: datetime
    started_at: datetime | None
    completed_at: datetime | None


class MetricsOut(BaseModel):
    total_tasks: int
    queued: int
    started: int
    in_progress: int
    completed: int
    failed: int
    needs_human: int
    success_rate: float
    open_prs: int
    average_duration_minutes: float
    simulated_tasks: int


# --- Leadership report ---
class TaskEvidence(BaseModel):
    """Per-task evidence for the leadership report."""

    task_id: int
    issue_url: str
    issue_title: str
    risk_score: int | None
    risk_level: str | None
    triage_decision: str | None
    initial_decision: str | None = None
    triage_reason: list[str] | None
    verification_plan: list[str] | None
    devin_session_url: str | None
    pr_url: str | None
    status: str
    outcome: str | None
    evidence: dict | None
    policy_version: str | None = None


class ReportOut(BaseModel):
    """Aggregate leadership report with per-task evidence."""

    issues_triaged: int
    auto_approved: int
    human_approved_after_preflight: int
    needs_human: int
    rejected: int
    sessions_started: int
    prs_opened: int
    success_rate: float
    estimated_engineer_minutes_saved: float
    high_risk_autonomous_changes: int
    tasks: list[TaskEvidence]
