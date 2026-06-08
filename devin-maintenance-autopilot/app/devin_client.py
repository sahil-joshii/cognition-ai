"""Thin client for the Devin v3 REST API.

Only two calls are needed for this orchestrator: create a session and read a
session's status. The client also knows how to map Devin's session status onto
our task lifecycle, and supports a simulation mode for credit-free demos/tests.

Docs: https://docs.devin.ai/api-reference/overview
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass

import httpx

from .config import Settings
from .models import TaskStatus


class DevinError(RuntimeError):
    """Raised when the Devin API returns an error or is unreachable."""


@dataclass
class SessionResult:
    session_id: str
    url: str
    status: str | None = None


@dataclass
class SessionDetail:
    session_id: str
    status: str | None
    status_enum: str | None
    pr_url: str | None
    structured_output: dict | None


def map_status(status: str | None, status_enum: str | None, has_pr: bool) -> TaskStatus:
    """Map Devin session status onto our task lifecycle.

    `status_enum` (preferred) values seen from the API:
        working, blocked, expired, finished, suspend_requested*, resume*
    `status` (legacy/string) values: running, blocked, finished, stopped, ...
    """
    s = (status_enum or status or "").lower()

    if s in {"finished", "completed", "exit", "stopped", "done", "expired_pr"}:
        return TaskStatus.completed
    if s in {"blocked", "suspend_requested", "suspend_requested_frontend"}:
        return TaskStatus.needs_human
    if s in {"expired", "error", "failed", "timeout"}:
        # An expired session that nonetheless produced a PR counts as completed.
        return TaskStatus.completed if has_pr else TaskStatus.failed
    if s in {"working", "running", "resumed", "resume_requested", "in_progress"}:
        return TaskStatus.in_progress
    # Unknown/blank -> assume still working rather than prematurely failing.
    return TaskStatus.in_progress


class DevinClient:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.simulate = settings.effective_dry_run

    # -- internal --
    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.settings.devin_api_key}",
            "Content-Type": "application/json",
        }

    def _org_url(self, path: str) -> str:
        base = self.settings.devin_api_base.rstrip("/")
        org = self.settings.devin_org_id
        return f"{base}/organizations/{org}{path}"

    # -- public --
    def create_session(self, prompt: str, *, tags: list[str] | None = None) -> SessionResult:
        if self.simulate:
            sid = f"sim-{uuid.uuid4().hex[:12]}"
            return SessionResult(
                session_id=sid,
                url=f"{self.settings.devin_app_base}/sessions/{sid}",
                status="simulated",
            )

        body: dict = {"prompt": prompt}
        if tags:
            body["tags"] = tags
        if self.settings.devin_playbook_id:
            body["playbook_id"] = self.settings.devin_playbook_id
        if self.settings.devin_create_as_user_id:
            body["create_as_user_id"] = self.settings.devin_create_as_user_id
        if self.settings.devin_max_acu_limit:
            body["max_acu_limit"] = self.settings.devin_max_acu_limit

        try:
            resp = httpx.post(
                self._org_url("/sessions"),
                headers=self._headers(),
                json=body,
                timeout=30.0,
            )
            resp.raise_for_status()
        except httpx.HTTPStatusError as exc:
            raise DevinError(
                f"Devin create_session failed: {exc.response.status_code} "
                f"{exc.response.text[:300]}"
            ) from exc
        except httpx.HTTPError as exc:
            raise DevinError(f"Devin create_session request error: {exc}") from exc

        data = resp.json()
        sid = data.get("session_id")
        if not sid:
            raise DevinError(f"Devin create_session returned no session_id: {data}")
        url = data.get("url") or f"{self.settings.devin_app_base}/sessions/{sid}"
        return SessionResult(session_id=sid, url=url, status=data.get("status"))

    def get_session(self, session_id: str) -> SessionDetail:
        if self.simulate or session_id.startswith("sim-"):
            # Simulated sessions resolve as completed with a fake PR so the
            # whole lifecycle (including metrics) is demonstrable offline.
            repo = self.settings.target_repo_full_name or "owner/repo"
            return SessionDetail(
                session_id=session_id,
                status="finished",
                status_enum="finished",
                pr_url=f"https://github.com/{repo}/pull/0 (simulated)",
                structured_output=None,
            )

        try:
            resp = httpx.get(
                self._org_url(f"/sessions/{session_id}"),
                headers=self._headers(),
                timeout=30.0,
            )
            resp.raise_for_status()
        except httpx.HTTPStatusError as exc:
            raise DevinError(
                f"Devin get_session failed: {exc.response.status_code} "
                f"{exc.response.text[:300]}"
            ) from exc
        except httpx.HTTPError as exc:
            raise DevinError(f"Devin get_session request error: {exc}") from exc

        data = resp.json()
        pr = data.get("pull_request") or {}
        return SessionDetail(
            session_id=session_id,
            status=data.get("status"),
            status_enum=data.get("status_enum"),
            pr_url=pr.get("url") if isinstance(pr, dict) else None,
            structured_output=data.get("structured_output"),
        )
