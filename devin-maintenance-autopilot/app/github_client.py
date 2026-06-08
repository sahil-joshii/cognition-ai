"""Minimal GitHub client for posting issue comments.

Used purely for observability (announcing lifecycle on the issue thread). All
calls are best-effort: a GitHub outage must never break task orchestration.
"""

from __future__ import annotations

import logging

import httpx

from .config import Settings

logger = logging.getLogger(__name__)


class GitHubClient:
    def __init__(self, settings: Settings):
        self.settings = settings

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.settings.github_token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }

    def post_issue_comment(
        self, repo_full_name: str, issue_number: int, body: str
    ) -> bool:
        """Post a comment. Returns True on success, False on any failure.

        Never raises: observability is best-effort and must not break the task.
        """
        if not self.settings.github_configured:
            logger.info(
                "GITHUB_TOKEN not set; skipping comment on %s#%s",
                repo_full_name,
                issue_number,
            )
            return False

        url = (
            f"{self.settings.github_api_base}/repos/"
            f"{repo_full_name}/issues/{issue_number}/comments"
        )
        try:
            resp = httpx.post(
                url, headers=self._headers(), json={"body": body}, timeout=20.0
            )
            resp.raise_for_status()
            return True
        except httpx.HTTPError as exc:
            logger.warning(
                "Failed to comment on %s#%s: %s", repo_full_name, issue_number, exc
            )
            return False
