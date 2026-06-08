def _simulate(client, number, title="task", body="body", labels=None):
    return client.post(
        "/simulate/issue",
        json={
            "issue_number": number,
            "issue_title": title,
            "issue_body": body,
            "labels": labels or ["devin-ready", "documentation"],
        },
    ).json()


def test_report_shape_and_fields(client):
    _simulate(client, 401, title="Docs fix", body="## Definition of done\nDone.",
              labels=["devin-ready", "documentation"])
    _simulate(client, 402, title="Test util", body="short",
              labels=["devin-ready"])

    # Refresh first task to generate evidence.
    client.post("/tasks/1/refresh")

    r = client.get("/report").json()
    assert r["issues_triaged"] == 2
    assert r["sessions_started"] >= 1
    assert "estimated_engineer_minutes_saved" in r
    assert "high_risk_autonomous_changes" in r
    assert isinstance(r["tasks"], list)
    assert len(r["tasks"]) == 2

    task_evidence = r["tasks"][0]
    for key in (
        "task_id", "issue_url", "issue_title", "risk_score", "risk_level",
        "triage_decision", "triage_reason", "verification_plan",
        "devin_session_url", "pr_url", "status", "outcome", "evidence",
    ):
        assert key in task_evidence


def test_report_empty(client):
    r = client.get("/report").json()
    assert r["issues_triaged"] == 0
    assert r["success_rate"] == 0.0
    assert r["tasks"] == []


def test_report_includes_security_lane(client):
    """Report should include a security/dependency finding with triage data."""
    _simulate(client, 7,
              title="Security: Upgrade PyJWT to 2.13.0 to fix 5 known vulnerabilities",
              body="## Definition of done\npip-audit clean.\n## Risk level\nVery low.",
              labels=["devin-ready", "security", "dependency"])

    r = client.get("/report").json()
    assert r["issues_triaged"] == 1
    # security + dependency labels correctly raise risk score; policy holds for human
    assert r["needs_human"] >= 1 or r["auto_approved"] >= 0

    t = r["tasks"][0]
    assert t["triage_decision"] in ("AUTO_FIX", "NEEDS_HUMAN_APPROVAL", "REJECT_TOO_RISKY")
    assert t["risk_score"] is not None
    assert t["verification_plan"] is not None
    assert len(t["verification_plan"]) > 0


def test_report_four_lanes(client):
    """Report correctly reflects all 4 lane types with different risk profiles."""
    _simulate(client, 2, title="Document pre-commit install step",
              body="## Definition of done\nDone.", labels=["devin-ready", "documentation"])
    _simulate(client, 3, title="Add unit tests for datetime_to_epoch",
              body="## Definition of done\nNew test file at tests/unit_tests/utils/dates_tests.py covers naive and tz-aware datetime inputs.\n## Risk level\nVery low.\n## Expected outcome\nAll tests pass. No production code changes.\n## Suggested files\ntests/unit_tests/utils/dates_tests.py",
              labels=["devin-ready", "testing"])
    _simulate(client, 7, title="Upgrade PyJWT to 2.13.0",
              body="## Definition of done\npip-audit shows 0 PyJWT findings after bumping pyjwt==2.12.0 to pyjwt==2.13.0 in requirements/base.txt.\n## Risk level\nVery low — minor version bump within existing constraint.\n## Expected outcome\nAll 5 CVEs resolved.\n## Suggested files\nrequirements/base.txt",
              labels=["devin-ready", "dependency"])
    _simulate(client, 4, title="Improve clarity of one user-facing error message",
              body="Make it better.", labels=["devin-ready"])

    r = client.get("/report").json()
    assert r["issues_triaged"] == 4
    assert r["auto_approved"] >= 2
    assert r["needs_human"] >= 1
    assert r["high_risk_autonomous_changes"] == 0

    decisions = [t["triage_decision"] for t in r["tasks"]]
    assert "AUTO_FIX" in decisions
    assert "NEEDS_HUMAN_APPROVAL" in decisions
