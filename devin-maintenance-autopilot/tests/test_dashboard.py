import os
import glob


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


def test_dashboard_four_lanes(client):
    """Simulate all 4 lane types and verify they appear in the dashboard."""
    # Docs lane
    client.post("/simulate/issue", json={
        "issue_number": 2,
        "issue_title": "Document pre-commit install step in CONTRIBUTING",
        "issue_body": "## Definition of done\nCONTRIBUTING.md updated.\n## Risk level\nVery low.",
        "labels": ["devin-ready", "documentation"],
    })
    # Testing lane
    client.post("/simulate/issue", json={
        "issue_number": 3,
        "issue_title": "Add unit tests for datetime_to_epoch",
        "issue_body": "## Definition of done\nTests pass.\n## Risk level\nLow.",
        "labels": ["devin-ready", "testing"],
    })
    # Security lane
    client.post("/simulate/issue", json={
        "issue_number": 7,
        "issue_title": "Security: Upgrade PyJWT to 2.13.0 to fix 5 known vulnerabilities",
        "issue_body": "## Definition of done\npip-audit clean.\n## Risk level\nVery low.",
        "labels": ["devin-ready", "security", "dependency"],
    })
    # Ambiguous / needs_human lane
    client.post("/simulate/issue", json={
        "issue_number": 4,
        "issue_title": "Improve clarity of one user-facing error message",
        "issue_body": "Make it better.",
        "labels": ["devin-ready"],
    })

    resp = client.get("/dashboard")
    assert resp.status_code == 200
    body = resp.text

    # All four issues should appear
    assert "Document pre-commit" in body
    assert "unit tests" in body or "datetime_to_epoch" in body
    assert "Upgrade PyJWT" in body or "Security" in body
    assert "Improve clarity" in body or "error message" in body

    # Decision badges
    assert "Auto Fix" in body
    assert "Needs Human" in body

    # Type chips
    assert "docs" in body.lower()
    assert "testing" in body.lower()
    assert "security" in body.lower()

    # Footer
    assert "high-risk autonomous changes" in body.lower()
    assert "review-ready" in body.lower()


def test_dashboard_has_footer(client):
    """Dashboard should have a footer status bar."""
    resp = client.get("/dashboard")
    body = resp.text
    assert "high-risk autonomous changes" in body.lower()
    assert "review-ready" in body.lower()
    assert "held for human input" in body.lower()


def test_no_script_interview_coaching_artifacts():
    """No coaching notes or presentation scripts should remain in the repo."""
    project_root = os.path.join(os.path.dirname(__file__), "..")
    # DEMO_SCRIPT.md should not exist
    assert not os.path.exists(os.path.join(project_root, "docs", "DEMO_SCRIPT.md")), \
        "docs/DEMO_SCRIPT.md should be deleted"

    # Scan non-test files for coaching language
    forbidden = ["narration", "talk track", "what to show", "say this",
                 "interview prep", "copy-paste this"]
    for ext in ("*.md", "*.html"):
        for fpath in glob.glob(os.path.join(project_root, "**", ext), recursive=True):
            with open(fpath) as f:
                content = f.read().lower()
            for term in forbidden:
                assert term not in content, \
                    f"Found '{term}' in {os.path.relpath(fpath, project_root)}"
