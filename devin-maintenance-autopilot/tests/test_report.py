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
    assert "human_approved_after_preflight" in r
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
    assert r["human_approved_after_preflight"] == 0
    assert r["tasks"] == []


def test_report_from_seeded_live_evidence(client):
    """Report from seeded data should show 3 PRs, 3 sessions, correct counts."""
    client.post("/seed/live-evidence")
    r = client.get("/report").json()

    assert r["issues_triaged"] == 4
    assert r["auto_approved"] == 2
    assert r["human_approved_after_preflight"] == 1
    assert r["needs_human"] == 1
    assert r["rejected"] == 0
    assert r["sessions_started"] == 3
    assert r["prs_opened"] == 3
    assert r["high_risk_autonomous_changes"] == 0
    assert r["success_rate"] == 1.0
    assert r["estimated_engineer_minutes_saved"] == 90.0


def test_report_security_lane_evidence(client):
    """Report should include PR #8 evidence for the security lane."""
    client.post("/seed/live-evidence")
    r = client.get("/report").json()

    # Find the security task (issue #7)
    security_tasks = [
        t for t in r["tasks"]
        if "Security" in (t["issue_title"] or "") or "PyJWT" in (t["issue_title"] or "")
    ]
    assert len(security_tasks) == 1
    sec = security_tasks[0]

    assert sec["triage_decision"] == "HUMAN_APPROVED_AFTER_PREFLIGHT"
    assert sec["status"] == "completed"
    assert sec["pr_url"] is not None
    assert "superset/pull/8" in sec["pr_url"]
    assert sec["devin_session_url"] is not None
    assert sec["evidence"] is not None
    assert "pyjwt" in sec["evidence"].get("change_summary", "").lower()
    assert sec["risk_score"] == 67
    assert sec["outcome"] == "review-ready PR"


def test_report_ambiguous_lane_held(client):
    """Ambiguous issue #4 should remain NEEDS_HUMAN and not started."""
    client.post("/seed/live-evidence")
    r = client.get("/report").json()

    ambiguous_tasks = [
        t for t in r["tasks"]
        if "Improve clarity" in (t["issue_title"] or "")
    ]
    assert len(ambiguous_tasks) == 1
    amb = ambiguous_tasks[0]

    assert amb["triage_decision"] == "NEEDS_HUMAN_APPROVAL"
    assert amb["status"] == "needs_human"
    assert amb["devin_session_url"] is None
    assert amb["pr_url"] is None
