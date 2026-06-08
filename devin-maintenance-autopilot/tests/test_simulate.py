def _payload(number=101, labels=None, body=None):
    """Build a simulation payload. Default is a well-structured docs issue
    that the policy layer classifies as AUTO_FIX."""
    return {
        "issue_number": number,
        "issue_title": "Clarify CONTRIBUTING setup steps",
        "issue_body": body or (
            "## Problem\nThe docs are unclear about X.\n"
            "## Expected outcome\nAdd missing step.\n"
            "## Suggested files to inspect\nCONTRIBUTING.md\n"
            "## Definition of done\nDocs include the step.\n"
            "## Risk level\nVery low."
        ),
        "labels": labels if labels is not None else ["devin-ready", "documentation"],
    }


def test_simulate_creates_task_and_session(client):
    resp = client.post("/simulate/issue", json=_payload())
    assert resp.status_code == 200
    data = resp.json()
    assert data["accepted"] is True
    assert data["status"] == "started"
    assert data["task_id"] is not None
    assert data["devin_session_url"]
    assert data["triage_decision"] == "AUTO_FIX"
    assert data["risk_score"] is not None

    # Task is persisted with triage data.
    task = client.get(f"/tasks/{data['task_id']}").json()
    assert task["status"] == "started"
    assert task["simulated"] is True
    assert task["devin_session_id"].startswith("sim-")
    assert task["risk_level"] is not None
    assert task["verification_plan"] is not None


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
    assert refreshed["evidence"] is not None


def test_ambiguous_issue_triaged_as_needs_human(client):
    """Short body, no documentation label → NEEDS_HUMAN_APPROVAL."""
    resp = client.post(
        "/simulate/issue",
        json=_payload(number=105, body="Fix something.", labels=["devin-ready"]),
    )
    data = resp.json()
    assert data["accepted"] is True
    assert data["triage_decision"] == "NEEDS_HUMAN_APPROVAL"
    assert data["status"] == "needs_human"
