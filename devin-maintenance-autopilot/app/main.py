"""FastAPI application: the orchestration & observability layer.

Endpoints:
    GET  /health
    POST /events/github          (real GitHub webhook, HMAC-verified)
    POST /simulate/issue         (local simulation for demos/tests)
    GET  /tasks
    GET  /tasks/{task_id}
    POST /tasks/{task_id}/refresh
    GET  /metrics
"""

from __future__ import annotations

import json
import logging

from fastapi import Depends, FastAPI, HTTPException, Request
from pydantic import ValidationError
from sqlmodel import Session, select

from . import __version__
from .config import Settings, get_settings
from .database import get_session, init_db
from .devin_client import DevinClient
from .github_client import GitHubClient
from .metrics import compute_metrics
from .models import Task
from .schemas import (
    EventResult,
    GitHubIssueEvent,
    GitHubLabel,
    MetricsOut,
    SimulateIssueRequest,
    TaskOut,
)
from .services import handle_issue_event, refresh_task
from .webhook import verify_signature

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("autopilot")

app = FastAPI(
    title="Devin Maintenance Autopilot",
    version=__version__,
    description=(
        "Turns approved GitHub issues into autonomous Devin work sessions, "
        "tracks the lifecycle, and reports outcomes. Devin is the remediation "
        "engine; this service is orchestration + observability only."
    ),
)


# --- dependencies ---
def get_devin(settings: Settings = Depends(get_settings)) -> DevinClient:
    return DevinClient(settings)


def get_github(settings: Settings = Depends(get_settings)) -> GitHubClient:
    return GitHubClient(settings)


@app.on_event("startup")
def _startup() -> None:
    init_db()
    settings = get_settings()
    logger.info(
        "Autopilot started. devin_configured=%s github_configured=%s dry_run=%s "
        "target_repo=%s required_label=%s",
        settings.devin_configured,
        settings.github_configured,
        settings.effective_dry_run,
        settings.target_repo_full_name or "(none)",
        settings.required_label,
    )


# --- routes ---
@app.get("/health")
def health(settings: Settings = Depends(get_settings)) -> dict:
    return {
        "status": "ok",
        "version": __version__,
        "devin_configured": settings.devin_configured,
        "github_configured": settings.github_configured,
        "dry_run": settings.effective_dry_run,
        "target_repo": settings.target_repo_full_name or None,
        "required_label": settings.required_label,
    }


@app.post("/events/github", response_model=EventResult)
async def github_webhook(
    request: Request,
    db: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
    devin: DevinClient = Depends(get_devin),
    github: GitHubClient = Depends(get_github),
) -> EventResult:
    raw = await request.body()
    signature = request.headers.get("X-Hub-Signature-256")
    if not verify_signature(raw, signature, settings.github_webhook_secret):
        raise HTTPException(status_code=401, detail="invalid webhook signature")
    if not settings.github_webhook_secret:
        logger.warning("GITHUB_WEBHOOK_SECRET not set — signature check skipped.")

    event_type = request.headers.get("X-GitHub-Event", "")
    if event_type == "ping":
        return EventResult(accepted=False, reason="pong")
    if event_type and event_type != "issues":
        return EventResult(accepted=False, reason=f"ignoring event type '{event_type}'")

    try:
        payload = json.loads(raw)
        event = GitHubIssueEvent.model_validate(payload)
    except (json.JSONDecodeError, ValidationError) as exc:
        raise HTTPException(status_code=422, detail=f"invalid payload: {exc}") from exc

    return handle_issue_event(db, event, settings, devin, github)


@app.post("/simulate/issue", response_model=EventResult)
def simulate_issue(
    body: SimulateIssueRequest,
    db: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
    devin: DevinClient = Depends(get_devin),
    github: GitHubClient = Depends(get_github),
) -> EventResult:
    """Simulate an eligible GitHub issue event without a real webhook."""
    repo = body.repo_full_name or settings.target_repo_full_name
    event = GitHubIssueEvent(
        action=body.action,
        issue={
            "number": body.issue_number,
            "title": body.issue_title,
            "body": body.issue_body,
            "html_url": body.html_url
            or f"https://github.com/{repo}/issues/{body.issue_number}",
            "labels": [GitHubLabel(name=name) for name in body.labels],
        },
        repository={"full_name": repo} if repo else None,
    )
    return handle_issue_event(db, event, settings, devin, github)


@app.get("/tasks", response_model=list[TaskOut])
def list_tasks(db: Session = Depends(get_session)) -> list[Task]:
    return list(db.exec(select(Task).order_by(Task.created_at.desc())).all())


@app.get("/tasks/{task_id}", response_model=TaskOut)
def get_task(task_id: int, db: Session = Depends(get_session)) -> Task:
    task = db.get(Task, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="task not found")
    return task


@app.post("/tasks/{task_id}/refresh", response_model=TaskOut)
def refresh(
    task_id: int,
    db: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
    devin: DevinClient = Depends(get_devin),
    github: GitHubClient = Depends(get_github),
) -> Task:
    task = db.get(Task, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="task not found")
    return refresh_task(db, task, settings, devin, github)


@app.get("/metrics", response_model=MetricsOut)
def metrics(db: Session = Depends(get_session)) -> MetricsOut:
    return compute_metrics(db)
