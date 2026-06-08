def test_dashboard_returns_html(client):
    resp = client.get("/dashboard")
    assert resp.status_code == 200
    assert "text/html" in resp.headers["content-type"]
    assert "Autonomous Maintenance Control Plane" in resp.text
    assert "autonomous coding" in resp.text  # thesis quote


def test_dashboard_with_tasks(client):
    client.post(
        "/simulate/issue",
        json={
            "issue_number": 501,
            "issue_title": "Update README links",
            "issue_body": "## Definition of done\nLinks updated.\n## Risk level\nVery low.",
            "labels": ["devin-ready", "documentation"],
        },
    )
    resp = client.get("/dashboard")
    assert resp.status_code == 200
    assert "Update README links" in resp.text
    assert "Auto Fix" in resp.text or "AUTO_FIX" in resp.text
