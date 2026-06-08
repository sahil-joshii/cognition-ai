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
    # Present on pull requests; lets us distinguish issues from PRs.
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
