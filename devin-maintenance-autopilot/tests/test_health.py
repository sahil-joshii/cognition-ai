def test_health(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    # No real Devin key in tests -> simulation mode is active.
    assert data["dry_run"] is True
    assert data["required_label"] == "devin-ready"
