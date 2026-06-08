"""FastAPI application: the Autonomous Maintenance Control Plane.

Endpoints:
    GET  /health
    POST /events/github          (real GitHub webhook, HMAC-verified)
    POST /simulate/issue         (local simulation for demos/tests)
    POST /sync/github            (sync real issues+PRs from GitHub API)
    GET  /tasks
    GET  /tasks/{task_id}
    POST /tasks/{task_id}/refresh
    GET  /metrics
    GET  /report                 (leadership report with per-task evidence)
    GET  /dashboard              (server-rendered HTML dashboard)
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from pydantic import ValidationError
from sqlmodel import Session, select

from . import __version__
from .config import Settings, get_settings
from .database import get_session, init_db
from .devin_client import DevinClient
from .github_client import GitHubClient
from .metrics import compute_metrics
from .models import Task
from .report import build_report
from .schemas import (
    EventResult,
    GitHubIssueEvent,
    GitHubLabel,
    MetricsOut,
    ReportOut,
    SimulateIssueRequest,
    TaskOut,
)
from .services import handle_issue_event, refresh_task
from .webhook import verify_signature

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("autopilot")

_templates_dir = Path(__file__).parent / "templates"
templates = Jinja2Templates(directory=str(_templates_dir))

app = FastAPI(
    title="Autonomous Maintenance Control Plane",
    version=__version__,
    description=(
        "Turns approved GitHub issues into autonomous Devin work sessions, "
        "triages risk with deterministic policy, tracks lifecycle, generates "
        "verification plans, and reports evidence. Devin is the execution "
        "engine; this service is orchestration, policy, and observability."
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


def _task_to_out(task: Task) -> TaskOut:
    """Convert Task ORM → TaskOut, deserializing JSON fields."""

    def _loads_list(raw: str | None) -> list | None:
        if not raw:
            return None
        try:
            return json.loads(raw)
        except (json.JSONDecodeError, TypeError):
            return None

    def _loads_dict(raw: str | None) -> dict | None:
        if not raw:
            return None
        try:
            return json.loads(raw)
        except (json.JSONDecodeError, TypeError):
            return None

    return TaskOut(
        id=task.id,
        repo_full_name=task.repo_full_name,
        issue_number=task.issue_number,
        issue_title=task.issue_title,
        issue_url=task.issue_url,
        status=task.status,
        error=task.error,
        devin_session_id=task.devin_session_id,
        devin_session_url=task.devin_session_url,
        pr_url=task.pr_url,
        simulated=task.simulated,
        risk_score=task.risk_score,
        risk_level=task.risk_level,
        triage_decision=task.triage_decision,
        triage_reason=_loads_list(task.triage_reason),
        policy_version=task.policy_version,
        verification_plan=_loads_list(task.verification_plan),
        evidence=_loads_dict(task.evidence),
        issue_labels=_loads_list(task.issue_labels),
        created_at=task.created_at,
        updated_at=task.updated_at,
        started_at=task.started_at,
        completed_at=task.completed_at,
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


@app.post("/sync/github")
def sync_github(
    db: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
):
    """Sync issues and PRs from GitHub into the app database.

    Fetches issues with the required label and open/closed PRs from the target
    repo, maps PRs to issues, runs policy triage, and upserts Task records.
    The dashboard and report then render from this real GitHub state.
    """
    from .github_sync import sync_from_github

    try:
        return sync_from_github(db, settings)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/tasks", response_model=list[TaskOut])
def list_tasks(db: Session = Depends(get_session)) -> list[TaskOut]:
    tasks = list(db.exec(select(Task).order_by(Task.created_at.desc())).all())
    return [_task_to_out(t) for t in tasks]


@app.get("/tasks/{task_id}", response_model=TaskOut)
def get_task(task_id: int, db: Session = Depends(get_session)) -> TaskOut:
    task = db.get(Task, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="task not found")
    return _task_to_out(task)


@app.post("/tasks/{task_id}/refresh", response_model=TaskOut)
def refresh(
    task_id: int,
    db: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
    devin: DevinClient = Depends(get_devin),
    github: GitHubClient = Depends(get_github),
) -> TaskOut:
    task = db.get(Task, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="task not found")
    refreshed = refresh_task(db, task, settings, devin, github)
    return _task_to_out(refreshed)


@app.get("/metrics", response_model=MetricsOut)
def metrics(db: Session = Depends(get_session)) -> MetricsOut:
    return compute_metrics(db)


@app.get("/report", response_model=ReportOut)
def report(db: Session = Depends(get_session)) -> ReportOut:
    return build_report(db)


@app.get("/dashboard", response_class=HTMLResponse)
def dashboard(request: Request, db: Session = Depends(get_session)) -> HTMLResponse:
    report_data = build_report(db)
    return templates.TemplateResponse(
        "dashboard.html", {"request": request, "report": report_data}
    )
