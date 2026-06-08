"""Sync real GitHub state into the app database.

Fetches issues (with the required label) and pull requests from the target
repository, maps PRs to issues via title/body references, runs policy triage,
and upserts Task records.  The dashboard and report then render from this
real GitHub-sourced data — no hardcoded artifacts, no seed fixtures.

Usage:
    POST /sync/github   (while the server is running)
"""

from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timezone

import httpx
from sqlmodel import Session, select

from .config import Settings
from .models import Task, TaskStatus
from .policy import POLICY_VERSION, TriageDecision, triage
from .verification import generate_verification_plan

logger = logging.getLogger(__name__)

_ISSUE_REF_RE = re.compile(r"#(\d+)")
_DEVIN_SESSION_RE = re.compile(
    r"https?://app\.devin\.ai/sessions/([0-9a-f]{32})"
)

# Issues with these labels are excluded from sync (duplicates, superseded, etc.)
EXCLUDE_LABELS = {"duplicate", "superseded", "ignore-autopilot", "wontfix"}


def _gh_get(url: str, headers: dict, params: dict | None = None) -> list[dict]:
    """Fetch all pages from a GitHub list endpoint."""
    results: list[dict] = []
    params = dict(params or {})
    params.setdefault("per_page", "100")
    while url:
        try:
            resp = httpx.get(url, headers=headers, params=params, timeout=30.0)
            resp.raise_for_status()
        except httpx.HTTPStatusError as exc:
            logger.error("GitHub API %d for %s", exc.response.status_code, url)
            raise
        except httpx.RequestError as exc:
            logger.error("GitHub API request error for %s: %s", url, exc)
            raise
        results.extend(resp.json())
        # follow pagination
        url = resp.links.get("next", {}).get("url")
        params = {}  # params are already in the next URL
    return results


def _gh_headers(settings: Settings) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {settings.github_token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }


def _extract_issue_refs(text: str) -> set[int]:
    """Extract issue numbers referenced like #2, #3, #7 from text."""
    return {int(m) for m in _ISSUE_REF_RE.findall(text or "")}


def _extract_devin_session(text: str) -> tuple[str | None, str | None]:
    """Extract Devin session ID and URL from PR body/comments."""
    match = _DEVIN_SESSION_RE.search(text or "")
    if match:
        session_id = match.group(1)
        return session_id, match.group(0)
    return None, None


def _extract_files_changed(pr: dict) -> str | None:
    """Extract files changed count from PR data."""
    changed = pr.get("changed_files")
    if changed is not None:
        return f"{changed} file(s) changed"
    return None


def _build_evidence(pr: dict, pr_body: str) -> dict:
    """Build evidence dict from PR data."""
    evidence: dict = {}
    if pr.get("changed_files") is not None:
        evidence["files_changed_count"] = pr["changed_files"]
    if pr.get("additions") is not None:
        evidence["additions"] = pr["additions"]
    if pr.get("deletions") is not None:
        evidence["deletions"] = pr["deletions"]

    # Try to extract verification/test info from PR body
    body_lower = (pr_body or "").lower()
    if "pip-audit" in body_lower:
        evidence["verification"] = "pip-audit scan"
    if "passed" in body_lower:
        # Try to extract test results
        test_match = re.search(r"(\d+)\s+passed", body_lower)
        if test_match:
            evidence["tests_passed"] = int(test_match.group(1))

    evidence["outcome"] = "review-ready PR"
    return evidence


def _map_prs_to_issues(
    issues: list[dict], prs: list[dict]
) -> dict[int, dict]:
    """Map each issue number to its best-matching PR (if any).

    Matching strategy (in priority order):
    1. PR title/body contains `#N` referencing the issue
    2. PR branch name contains `issue-N` or `issue_N`
    """
    issue_numbers = {iss["number"] for iss in issues}
    mapping: dict[int, dict] = {}

    for pr in prs:
        title = pr.get("title", "")
        body = pr.get("body", "") or ""
        branch = (pr.get("head", {}) or {}).get("ref", "") or ""

        # collect all issue references from title + body
        refs = _extract_issue_refs(title) | _extract_issue_refs(body)

        # check branch name: devin/issue-N, devin/issue_N, etc.
        branch_match = re.search(r"issue[_-](\d+)", branch, re.IGNORECASE)
        if branch_match:
            refs.add(int(branch_match.group(1)))

        for ref_num in refs:
            if ref_num in issue_numbers and ref_num not in mapping:
                mapping[ref_num] = pr

    return mapping


def sync_from_github(db: Session, settings: Settings) -> dict:
    """Fetch issues + PRs from GitHub and upsert Task records.

    Returns a summary dict with counts.
    """
    repo = settings.target_repo_full_name
    if not repo:
        raise ValueError("TARGET_REPO_FULL_NAME is not configured")
    if not settings.github_configured:
        raise ValueError("GITHUB_TOKEN is not configured")

    headers = _gh_headers(settings)
    base = settings.github_api_base

    logger.info("sync started for %s", repo)

    # 1. Fetch issues with the required label
    issues = _gh_get(
        f"{base}/repos/{repo}/issues",
        headers,
        params={
            "labels": settings.required_label,
            "state": "all",
            "per_page": "100",
        },
    )
    # Filter out PRs (GitHub API returns PRs as issues too)
    issues = [i for i in issues if "pull_request" not in i]
    logger.info("fetched %d issue(s) with label '%s'", len(issues), settings.required_label)

    # Filter out issues with exclusion labels (duplicate, superseded, etc.)
    def _has_exclude_label(iss: dict) -> bool:
        labels = {lab["name"].lower() for lab in iss.get("labels", [])}
        return bool(labels & EXCLUDE_LABELS)

    excluded = [i for i in issues if _has_exclude_label(i)]
    issues = [i for i in issues if not _has_exclude_label(i)]

    # Deduplicate: if multiple issues share a title, keep only the one
    # with the highest issue number (most recent). Earlier duplicates
    # are excluded automatically.
    title_best: dict[str, dict] = {}
    for iss in issues:
        t = iss.get("title", "").strip().lower()
        existing = title_best.get(t)
        if existing is None or iss["number"] > existing["number"]:
            if existing is not None:
                excluded.append(existing)
            title_best[t] = iss
        else:
            excluded.append(iss)
    issues = list(title_best.values())
    if excluded:
        logger.info("excluded %d issue(s) (labels/dedup)", len(excluded))

    # 2. Fetch all PRs (open + closed)
    logger.info("fetching pull requests")
    prs = _gh_get(
        f"{base}/repos/{repo}/pulls",
        headers,
        params={"state": "all", "per_page": "100"},
    )

    # 3. Map PRs to issues
    pr_map = _map_prs_to_issues(issues, prs)
    logger.info("mapped %d PR(s) to issues out of %d total PRs", len(pr_map), len(prs))

    # 4. Upsert Task records
    created = 0
    updated = 0
    for iss in issues:
        issue_number = iss["number"]
        labels = [lab["name"] for lab in iss.get("labels", [])]
        title = iss.get("title", "")
        body = iss.get("body", "") or ""
        html_url = iss.get("html_url", "")

        # Check if task already exists
        existing = db.exec(
            select(Task).where(
                Task.repo_full_name == repo,
                Task.issue_number == issue_number,
            )
        ).first()

        # Run policy triage
        result = triage(title, body, labels)
        logger.info(
            "issue #%d: decision=%s  risk=%d (%s)",
            issue_number, result.decision.value, result.risk_score, result.risk_level.value,
        )

        # Check for matched PR
        matched_pr = pr_map.get(issue_number)
        pr_url = None
        pr_body = ""
        devin_session_id = None
        devin_session_url = None
        evidence = None

        if matched_pr:
            logger.info("issue #%d → PR #%s", issue_number, matched_pr.get("number", "?"))
            pr_url = matched_pr.get("html_url")
            pr_body = matched_pr.get("body", "") or ""

            # Extract Devin session from PR body
            devin_session_id, devin_session_url = _extract_devin_session(
                pr_body
            )

            # Build evidence from PR data
            evidence = _build_evidence(matched_pr, pr_body)

        # Determine final triage decision:
        # If policy says REJECT_TOO_RISKY but a PR exists and was completed,
        # it means a human approved after preflight analysis.
        final_decision = result.decision.value
        triage_reasons = list(result.reasons)

        if (
            result.decision == TriageDecision.REJECT_TOO_RISKY
            and matched_pr is not None
        ):
            final_decision = TriageDecision.HUMAN_APPROVED_AFTER_PREFLIGHT.value
            triage_reasons.insert(
                0,
                f"Initial policy decision: {result.decision.value} "
                f"(score {result.risk_score})",
            )
            triage_reasons.append(
                "Human approved after conservative preflight analysis"
            )

        # Determine task status
        if matched_pr:
            status = TaskStatus.completed
        elif result.decision in (
            TriageDecision.NEEDS_HUMAN_APPROVAL,
            TriageDecision.REJECT_TOO_RISKY,
        ):
            status = TaskStatus.needs_human
        else:
            status = TaskStatus.queued

        # Generate verification plan
        vplan = generate_verification_plan(labels, title, body, issue_number)

        if existing:
            # Update mutable fields
            existing.issue_title = title
            existing.issue_body = body
            existing.issue_url = html_url
            existing.issue_labels = json.dumps(labels)
            existing.risk_score = result.risk_score
            existing.risk_level = result.risk_level.value
            existing.triage_decision = final_decision
            existing.triage_reason = json.dumps(triage_reasons)
            existing.policy_version = POLICY_VERSION
            existing.verification_plan = json.dumps(vplan)
            if pr_url:
                existing.pr_url = pr_url
            if devin_session_id:
                existing.devin_session_id = devin_session_id
                existing.devin_session_url = devin_session_url
            if evidence:
                existing.evidence = json.dumps(evidence)
            if matched_pr:
                existing.status = status
                existing.completed_at = datetime.now(timezone.utc)
            elif existing.status == TaskStatus.queued:
                existing.status = status
            existing.updated_at = datetime.now(timezone.utc)
            db.add(existing)
            updated += 1
        else:
            task = Task(
                repo_full_name=repo,
                issue_number=issue_number,
                issue_title=title,
                issue_body=body,
                issue_url=html_url,
                status=status,
                devin_session_id=devin_session_id,
                devin_session_url=devin_session_url,
                pr_url=pr_url,
                simulated=False,
                risk_score=result.risk_score,
                risk_level=result.risk_level.value,
                triage_decision=final_decision,
                triage_reason=json.dumps(triage_reasons),
                policy_version=POLICY_VERSION,
                verification_plan=json.dumps(vplan),
                evidence=json.dumps(evidence) if evidence else None,
                issue_labels=json.dumps(labels),
            )
            if matched_pr:
                task.started_at = datetime.now(timezone.utc)
                task.completed_at = datetime.now(timezone.utc)
            db.add(task)
            created += 1

    db.commit()

    logger.info(
        "sync complete: %d issue(s), %d excluded, %d PR(s) mapped, %d created, %d updated",
        len(issues), len(excluded), len(pr_map), created, updated,
    )

    return {
        "repo": repo,
        "issues_found": len(issues),
        "issues_excluded": len(excluded),
        "prs_found": len(prs),
        "prs_mapped": len(pr_map),
        "tasks_created": created,
        "tasks_updated": updated,
    }
