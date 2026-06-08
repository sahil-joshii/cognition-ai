def _simulate(client, number):
    return client.post(
        "/simulate/issue",
        json={
            "issue_number": number,
            "issue_title": f"task {number}",
            "issue_body": "body",
            "labels": ["devin-ready"],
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
    # One settled outcome, all successful.
    assert m["success_rate"] == 1.0
    assert m["open_prs"] == 1
    # Required keys for the leadership dashboard are present.
    for key in (
        "total_tasks",
        "started",
        "completed",
        "failed",
        "needs_human",
        "success_rate",
        "open_prs",
        "average_duration_minutes",
    ):
        assert key in m


def test_metrics_empty(client):
    m = client.get("/metrics").json()
    assert m["total_tasks"] == 0
    assert m["success_rate"] == 0.0
    assert m["average_duration_minutes"] == 0.0
