import hashlib
import hmac
import json

from app.webhook import verify_signature


def _sign(body: bytes, secret: str) -> str:
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def test_verify_signature_valid():
    body = b'{"a": 1}'
    secret = "s3cret"
    assert verify_signature(body, _sign(body, secret), secret)


def test_verify_signature_invalid():
    assert not verify_signature(b"{}", "sha256=deadbeef", "s3cret")


def test_verify_signature_no_secret_allows():
    # Dev/demo mode: when no secret configured, accept (caller warns).
    assert verify_signature(b"{}", None, "")


def test_webhook_issues_event_accepted(client):
    payload = {
        "action": "labeled",
        "issue": {
            "number": 201,
            "title": "Clarify CONTRIBUTING setup steps",
            "body": (
                "## Problem\nMissing pre-commit install step.\n"
                "## Expected outcome\nAdd the step.\n"
                "## Suggested files to inspect\nCONTRIBUTING.md\n"
                "## Definition of done\nDocs include step.\n"
                "## Risk level\nVery low."
            ),
            "html_url": "https://github.com/o/r/issues/201",
            "labels": [{"name": "devin-ready"}, {"name": "documentation"}],
        },
        "repository": {"full_name": "sahil-joshii/superset"},
    }
    raw = json.dumps(payload)
    resp = client.post(
        "/events/github",
        content=raw,
        headers={"X-GitHub-Event": "issues", "Content-Type": "application/json"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["accepted"] is True
    assert data["status"] == "started"
    assert data["triage_decision"] == "AUTO_FIX"


def test_webhook_ping_pongs(client):
    resp = client.post(
        "/events/github",
        content="{}",
        headers={"X-GitHub-Event": "ping"},
    )
    assert resp.status_code == 200
    assert resp.json()["reason"] == "pong"


def test_webhook_ignores_pull_request_event(client):
    resp = client.post(
        "/events/github",
        content="{}",
        headers={"X-GitHub-Event": "pull_request"},
    )
    assert resp.status_code == 200
    assert "ignoring" in resp.json()["reason"]
