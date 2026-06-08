"""Tests for the dashboard and report routes.

No real GitHub API calls — uses mocked httpx responses.
"""

import os
import glob
from unittest.mock import patch, MagicMock

import httpx

from tests.test_github_sync import MOCK_ISSUES, MOCK_PRS, _mock_gh_get


def _sync(client, settings):
    """Helper: run GitHub sync with mocked API."""
    settings.github_token = "test-token"
    settings.target_repo_full_name = "sahil-joshii/superset"
    with patch("app.github_sync.httpx.get", side_effect=_mock_gh_get):
        client.post("/sync/github")


def test_dashboard_returns_html(client):
    resp = client.get("/dashboard")
    assert resp.status_code == 200
    assert "text/html" in resp.headers["content-type"]
    assert "Autonomous Maintenance Control Plane" in resp.text


def test_dashboard_empty_state(client):
    """Empty DB should show instructions to run sync."""
    resp = client.get("/dashboard")
    body = resp.text
    assert "No tasks synced yet" in body
    assert "POST" in body
    assert "/sync/github" in body


def test_dashboard_has_metric_strip(client, settings):
    """Dashboard should contain the executive metric labels after sync."""
    _sync(client, settings)
    resp = client.get("/dashboard")
    body = resp.text
    for label in [
        "Issues / Findings Triaged",
        "Auto-Approved",
        "Human-Approved Preflight",
        "PRs Opened",
        "Est. Minutes Saved",
        "High-Risk Auto Changes",
    ]:
        assert label in body, f"Missing metric label: {label}"


def test_dashboard_has_pipeline_stages(client, settings):
    """Dashboard should contain the pipeline bar stages."""
    _sync(client, settings)
    resp = client.get("/dashboard")
    body = resp.text
    for stage in ["Intake", "Policy Triage", "Devin Session", "PR Opened", "Evidence Captured"]:
        assert stage in body, f"Missing pipeline stage: {stage}"


def test_dashboard_has_filter_chips(client, settings):
    """Dashboard should contain client-side filter chips."""
    _sync(client, settings)
    resp = client.get("/dashboard")
    body = resp.text
    for chip in ["All", "Auto-fix", "Needs human", "Completed", "Security", "Testing", "Docs"]:
        assert chip in body, f"Missing filter chip: {chip}"


def test_dashboard_has_footer(client, settings):
    """Dashboard should have a footer status bar."""
    _sync(client, settings)
    resp = client.get("/dashboard")
    body = resp.text
    assert "high-risk autonomous changes" in body.lower()
    assert "review-ready" in body.lower()
    assert "held for human input" in body.lower()


def test_dashboard_with_synced_data(client, settings):
    """Sync from GitHub and verify dashboard shows all 4 lanes correctly."""
    _sync(client, settings)
    resp = client.get("/dashboard")
    assert resp.status_code == 200
    body = resp.text

    # All four issues should appear
    assert "Document pre-commit" in body
    assert "unit tests" in body or "datetime_to_epoch" in body
    assert "PyJWT" in body or "Security" in body
    assert "Improve clarity" in body or "error message" in body

    # Decision badges
    assert "Auto Fix" in body
    assert "Preflight Approved" in body
    assert "Needs Human" in body

    # Type chips
    assert "docs" in body.lower()
    assert "testing" in body.lower()
    assert "security" in body.lower()


def test_dashboard_shows_3_prs_and_3_sessions(client, settings):
    """Synced data should show 3 PRs opened and 3 sessions started."""
    _sync(client, settings)
    resp = client.get("/dashboard")
    body = resp.text

    # The metric card should show 3 PRs opened
    assert ">3<" in body.replace(" ", "")

    # Footer should show 3 review-ready PRs
    assert "3 review-ready PRs" in body

    # Footer should show 1 scanner-driven finding remediated
    assert "1 scanner-driven finding" in body


def test_dashboard_security_lane_is_preflight_approved(client, settings):
    """Security lane should show as human-approved after preflight."""
    _sync(client, settings)
    resp = client.get("/dashboard")
    body = resp.text
    assert "Preflight Approved" in body
    assert "Rejected" not in body


def test_dashboard_template_has_no_hardcoded_urls():
    """Dashboard template must not contain hardcoded PR/session URLs."""
    template_path = os.path.join(
        os.path.dirname(__file__), "..", "app", "templates", "dashboard.html"
    )
    with open(template_path) as f:
        content = f.read()

    assert "github.com/sahil-joshii/superset/pull/" not in content
    assert "github.com/sahil-joshii/superset/issues/" not in content
    assert "app.devin.ai/sessions/" not in content


def test_report_has_no_hardcoded_urls():
    """Report builder must not contain hardcoded PR/session URLs."""
    report_path = os.path.join(
        os.path.dirname(__file__), "..", "app", "report.py"
    )
    with open(report_path) as f:
        content = f.read()

    assert "github.com/sahil-joshii/superset/pull/" not in content
    assert "github.com/sahil-joshii/superset/issues/" not in content
    assert "app.devin.ai/sessions/" not in content


def test_dashboard_high_risk_auto_changes_zero(client, settings):
    """High-risk autonomous changes should be 0 even after sync."""
    _sync(client, settings)
    report = client.get("/report").json()
    assert report["high_risk_autonomous_changes"] == 0


def test_dashboard_has_activity_timeline(client, settings):
    """Synced dashboard should contain the Activity & Evidence Timeline section."""
    _sync(client, settings)
    resp = client.get("/dashboard")
    body = resp.text
    assert "Activity" in body
    assert "Timeline" in body


def test_timeline_shows_sync_summary(client, settings):
    """Timeline should show a GitHub sync summary entry."""
    _sync(client, settings)
    body = client.get("/dashboard").text
    assert "GitHub sync" in body
    assert "triaged" in body
    assert "mapped" in body


def test_timeline_shows_policy_decisions(client, settings):
    """Timeline should show policy decisions for each issue."""
    _sync(client, settings)
    body = client.get("/dashboard").text
    assert "AUTO_FIX" in body
    assert "NEEDS_HUMAN" in body
    # Security issue should mention HIGH_RISK or preflight
    assert "HIGH_RISK" in body or "preflight" in body.lower()


def test_timeline_shows_devin_sessions(client, settings):
    """Timeline should mention Devin completing tasks with session links."""
    _sync(client, settings)
    body = client.get("/dashboard").text
    assert "Devin completed" in body
    assert "Session" in body


def test_timeline_shows_held_task(client, settings):
    """Timeline should show the held task awaiting human clarification."""
    _sync(client, settings)
    body = client.get("/dashboard").text
    assert "held" in body.lower()
    assert "human" in body.lower() or "clarification" in body.lower()


def test_timeline_has_no_hardcoded_urls():
    """Timeline section (in template) must not contain hardcoded URLs."""
    template_path = os.path.join(
        os.path.dirname(__file__), "..", "app", "templates", "dashboard.html"
    )
    with open(template_path) as f:
        content = f.read()
    # No hardcoded issue/PR/session URLs in the timeline or anywhere
    assert "github.com/sahil-joshii/superset/pull/" not in content
    assert "github.com/sahil-joshii/superset/issues/" not in content
    assert "app.devin.ai/sessions/" not in content


def test_no_coaching_artifacts_in_docs():
    """No coaching notes or presentation scripts should remain in docs."""
    project_root = os.path.join(os.path.dirname(__file__), "..")
    assert not os.path.exists(os.path.join(project_root, "docs", "DEMO_SCRIPT.md")), \
        "docs/DEMO_SCRIPT.md should be deleted"

    forbidden = ["narration", "talk track", "what to show", "say this",
                 "interview prep", "copy-paste this"]
    for ext in ("*.md", "*.html"):
        for fpath in glob.glob(os.path.join(project_root, "**", ext), recursive=True):
            with open(fpath) as f:
                content = f.read().lower()
            for term in forbidden:
                assert term not in content, \
                    f"Found '{term}' in {os.path.relpath(fpath, project_root)}"
