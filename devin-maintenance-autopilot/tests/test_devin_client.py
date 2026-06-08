import httpx
import pytest
import respx

from app.config import Settings
from app.devin_client import DevinClient, DevinError, map_status
from app.models import TaskStatus


@pytest.mark.parametrize(
    "status,status_enum,has_pr,expected",
    [
        (None, "working", False, TaskStatus.in_progress),
        ("running", None, False, TaskStatus.in_progress),
        (None, "blocked", False, TaskStatus.needs_human),
        (None, "finished", True, TaskStatus.completed),
        (None, "finished", False, TaskStatus.completed),
        (None, "expired", False, TaskStatus.failed),
        (None, "expired", True, TaskStatus.completed),
        ("error", None, False, TaskStatus.failed),
        (None, None, False, TaskStatus.in_progress),
    ],
)
def test_map_status(status, status_enum, has_pr, expected):
    assert map_status(status, status_enum, has_pr) == expected


def _live_settings() -> Settings:
    return Settings(
        devin_api_key="cog_test",
        devin_org_id="org-123",
        dry_run=False,
        devin_api_base="https://api.devin.ai/v3",
    )


@respx.mock
def test_create_session_calls_v3_api():
    settings = _live_settings()
    route = respx.post(
        "https://api.devin.ai/v3/organizations/org-123/sessions"
    ).mock(
        return_value=httpx.Response(
            200,
            json={
                "session_id": "devin-abc",
                "url": "https://app.devin.ai/sessions/devin-abc",
                "status": "running",
            },
        )
    )
    client = DevinClient(settings)
    assert client.simulate is False
    result = client.create_session("do the thing", tags=["t"])
    assert route.called
    assert result.session_id == "devin-abc"
    assert result.status == "running"
    sent = route.calls.last.request
    assert sent.headers["Authorization"] == "Bearer cog_test"


@respx.mock
def test_create_session_raises_on_http_error():
    settings = _live_settings()
    respx.post("https://api.devin.ai/v3/organizations/org-123/sessions").mock(
        return_value=httpx.Response(403, json={"detail": "forbidden"})
    )
    with pytest.raises(DevinError):
        DevinClient(settings).create_session("x")


@respx.mock
def test_get_session_parses_pull_request():
    settings = _live_settings()
    respx.get(
        "https://api.devin.ai/v3/organizations/org-123/sessions/devin-abc"
    ).mock(
        return_value=httpx.Response(
            200,
            json={
                "session_id": "devin-abc",
                "status": "finished",
                "status_enum": "finished",
                "pull_request": {"url": "https://github.com/o/r/pull/5"},
            },
        )
    )
    detail = DevinClient(settings).get_session("devin-abc")
    assert detail.pr_url == "https://github.com/o/r/pull/5"
    assert detail.status_enum == "finished"
