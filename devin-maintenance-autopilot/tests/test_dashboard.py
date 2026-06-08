import os
import glob
import re


def test_dashboard_returns_html(client):
    resp = client.get("/dashboard")
    assert resp.status_code == 200
    assert "text/html" in resp.headers["content-type"]
    assert "Autonomous Maintenance Control Plane" in resp.text
    assert "Policy-gated Devin execution" in resp.text


def test_dashboard_has_metric_strip(client):
    """Dashboard should contain the executive metric labels."""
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


def test_dashboard_has_pipeline_stages(client):
    """Dashboard should contain the pipeline bar stages."""
    resp = client.get("/dashboard")
    body = resp.text
    for stage in ["Intake", "Policy Triage", "Devin Session", "PR Opened", "Evidence Captured"]:
        assert stage in body, f"Missing pipeline stage: {stage}"


def test_dashboard_has_filter_chips(client):
    """Dashboard should contain client-side filter chips."""
    resp = client.get("/dashboard")
    body = resp.text
    for chip in ["All", "Auto-fix", "Needs human", "Completed", "Security", "Testing", "Docs"]:
        assert chip in body, f"Missing filter chip: {chip}"


def test_dashboard_has_footer(client):
    """Dashboard should have a footer status bar."""
    resp = client.get("/dashboard")
    body = resp.text
    assert "high-risk autonomous changes" in body.lower()
    assert "review-ready" in body.lower()
    assert "held for human input" in body.lower()


def test_dashboard_with_seeded_live_evidence(client):
    """Seed live evidence and verify dashboard shows all 4 lanes correctly."""
    seed_resp = client.post("/seed/live-evidence")
    assert seed_resp.status_code == 200
    assert seed_resp.json()["seeded"] == 4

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


def test_dashboard_shows_3_prs_and_3_sessions_from_seed(client):
    """Seeded data should show 3 PRs opened and 3 sessions started."""
    client.post("/seed/live-evidence")
    resp = client.get("/dashboard")
    body = resp.text

    # The metric card should show 3 PRs opened
    assert ">3<" in body.replace(" ", "")  # matches <div class="value">3</div>

    # Footer should show 3 review-ready PRs
    assert "3 review-ready PRs" in body

    # Footer should show 1 scanner-driven finding remediated
    assert "1 scanner-driven finding" in body


def test_dashboard_security_lane_is_preflight_approved(client):
    """Security lane should show as human-approved after preflight, not rejected."""
    client.post("/seed/live-evidence")
    resp = client.get("/dashboard")
    body = resp.text

    # The security row should have "Preflight Approved" badge
    assert "Preflight Approved" in body
    # It should NOT show as "Rejected" for the security lane
    # (there should be no REJECT_TOO_RISKY in the seeded data)
    assert "Rejected" not in body


def test_dashboard_template_has_no_hardcoded_urls():
    """Dashboard template must not contain hardcoded PR/session URLs."""
    template_path = os.path.join(
        os.path.dirname(__file__), "..", "app", "templates", "dashboard.html"
    )
    with open(template_path) as f:
        content = f.read()

    # No hardcoded GitHub PR/issue URLs
    assert "github.com/sahil-joshii/superset/pull/" not in content
    assert "github.com/sahil-joshii/superset/issues/" not in content
    # No hardcoded Devin session URLs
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


def test_dashboard_high_risk_auto_changes_zero(client):
    """High-risk autonomous changes should be 0 even with seeded data."""
    client.post("/seed/live-evidence")
    report = client.get("/report").json()
    assert report["high_risk_autonomous_changes"] == 0


def test_no_coaching_artifacts_in_docs():
    """No coaching notes or presentation scripts should remain in docs."""
    project_root = os.path.join(os.path.dirname(__file__), "..")
    # DEMO_SCRIPT.md should not exist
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
