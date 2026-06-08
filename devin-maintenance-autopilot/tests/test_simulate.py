def _payload(number=101, labels=None):
    return {
        "issue_number": number,
        "issue_title": "Clarify CONTRIBUTING setup steps",
        "issue_body": "The docs are unclear about X.",
        "labels": labels if labels is not None else ["devin-ready"],
    }


def test_simulate_creates_task_and_session(client):
    resp = client.post("/simulate/issue", json=_payload())
    assert resp.status_code == 200
    data = resp.json()
    assert data["accepted"] is True
    assert data["status"] == "started"
    assert data["task_id"] is not None
    assert data["devin_session_url"]

    # Task is persisted and visible.
    task = client.get(f"/tasks/{data['task_id']}").json()
    assert task["status"] == "started"
    assert task["simulated"] is True
    assert task["devin_session_id"].startswith("sim-")


def test_simulate_rejects_without_label(client):
    resp = client.post("/simulate/issue", json=_payload(number=102, labels=["bug"]))
    assert resp.status_code == 200
    data = resp.json()
    assert data["accepted"] is False
    assert "missing required label" in data["reason"]


def test_simulate_dedupes_same_issue(client):
    first = client.post("/simulate/issue", json=_payload(number=103)).json()
    assert first["accepted"] is True
    second = client.post("/simulate/issue", json=_payload(number=103)).json()
    assert second["accepted"] is False
    assert "duplicate" in second["reason"]
    assert second["task_id"] == first["task_id"]


def test_refresh_moves_simulated_task_to_completed(client):
    created = client.post("/simulate/issue", json=_payload(number=104)).json()
    task_id = created["task_id"]
    refreshed = client.post(f"/tasks/{task_id}/refresh").json()
    assert refreshed["status"] == "completed"
    assert refreshed["pr_url"]
    assert refreshed["completed_at"] is not None
