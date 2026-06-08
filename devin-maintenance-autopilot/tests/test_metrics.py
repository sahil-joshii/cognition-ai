def _simulate(client, number):
    """Submit a well-structured docs issue that passes AUTO_FIX triage."""
    return client.post(
        "/simulate/issue",
        json={
            "issue_number": number,
            "issue_title": f"task {number}",
            "issue_body": (
                "## Problem\nDocs need update.\n"
                "## Expected outcome\nClarify setup.\n"
                "## Suggested files to inspect\nREADME.md\n"
                "## Definition of done\nDocs updated.\n"
                "## Risk level\nVery low."
            ),
            "labels": ["devin-ready", "documentation"],
        },
    ).json()


def test_metrics_shape_and_counts(client):
    # Start three tasks; complete one via refresh.
    a = _simulate(client, 301)
    _simulate(client, 302)
    _simulate(client, 303)
    client.post(f"/tasks/{a['task_id']}/refresh")

    m = client.get("/metrics").json()
    assert m["total_tasks"] == 3
    assert m["completed"] == 1
    assert m["started"] == 2
    assert m["simulated_tasks"] == 3
    assert m["success_rate"] == 1.0
    assert m["open_prs"] == 1
    for key in (
        "total_tasks", "started", "completed", "failed", "needs_human",
        "success_rate", "open_prs", "average_duration_minutes",
    ):
        assert key in m


def test_metrics_empty(client):
    m = client.get("/metrics").json()
    assert m["total_tasks"] == 0
    assert m["success_rate"] == 0.0
    assert m["average_duration_minutes"] == 0.0
