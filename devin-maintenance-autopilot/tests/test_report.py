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
