"""Tests for POST /sync/github with mocked GitHub API responses.

No real GitHub API calls are made. httpx responses are mocked to return
realistic issue/PR data matching the live take-home evidence.
"""

from unittest.mock import patch, MagicMock

import httpx

# --- Mock GitHub data matching real repo state ---

MOCK_ISSUES = [
    {
        "number": 2,
        "title": "Document pre-commit install step in CONTRIBUTING",
        "body": (
            "## Definition of done\n"
            "CONTRIBUTING.md updated with pre-commit install instructions.\n"
            "## Risk level\nVery low.\n"
            "## Expected outcome\nNew developers can set up pre-commit hooks.\n"
            "## Suggested files\nCONTRIBUTING.md"
        ),
        "html_url": "https://github.com/sahil-joshii/superset/issues/2",
        "labels": [{"name": "devin-ready"}, {"name": "documentation"}],
        "state": "open",
    },
    {
        "number": 3,
        "title": "Add unit tests for a small pure utility function",
        "body": (
            "## Definition of done\n"
            "New test file covering datetime_to_epoch.\n"
            "## Risk level\nVery low.\n"
            "## Expected outcome\nAll tests pass.\n"
            "## Suggested files\ntests/unit_tests/utils/dates_tests.py"
        ),
        "html_url": "https://github.com/sahil-joshii/superset/issues/3",
        "labels": [{"name": "devin-ready"}, {"name": "testing"}],
        "state": "open",
    },
    {
        "number": 7,
        "title": "Security: Upgrade PyJWT to 2.13.0 to fix 5 known vulnerabilities",
        "body": (
            "## Problem\npip-audit reports 5 CVEs in PyJWT 2.12.0.\n"
            "## Definition of done\npip-audit shows 0 PyJWT findings.\n"
            "## Risk level\nVery low.\n"
            "## Suggested files\nrequirements/base.txt"
        ),
        "html_url": "https://github.com/sahil-joshii/superset/issues/7",
        "labels": [
            {"name": "devin-ready"},
            {"name": "security"},
            {"name": "dependency"},
        ],
        "state": "open",
    },
    {
        "number": 4,
        "title": "Improve clarity of one user-facing error message or docstring",
        "body": (
            "## Problem\n"
            "Some error messages / docstrings are terse and don't tell the user "
            "how to recover. A single clearer message improves the developer/user "
            "experience.\n"
            "## Expected outcome\n"
            "Improve exactly one user-facing error message or a single public "
            "function's docstring to be clearer and more actionable.\n"
            "## Suggested files to inspect\n"
            "- Grep for a `raise ValueError(...)` with a terse message\n"
            "- Or a thin docstring on a public utility\n"
            "## Definition of done\n"
            "- One clearer message or docstring\n"
            "- No production code behavior changes"
        ),
        "html_url": "https://github.com/sahil-joshii/superset/issues/4",
        "labels": [{"name": "devin-ready"}],
        "state": "open",
    },
]

# Issue #1 is a duplicate of #2 (same title)
MOCK_ISSUE_DUPLICATE = {
    "number": 1,
    "title": "Document pre-commit install step in CONTRIBUTING",
    "body": "Same as #2.",
    "html_url": "https://github.com/sahil-joshii/superset/issues/1",
    "labels": [{"name": "devin-ready"}, {"name": "documentation"}],
    "state": "open",
}

# Issue with an exclusion label
MOCK_ISSUE_SUPERSEDED = {
    "number": 99,
    "title": "Old task",
    "body": "Superseded.",
    "html_url": "https://github.com/sahil-joshii/superset/issues/99",
    "labels": [{"name": "devin-ready"}, {"name": "superseded"}],
    "state": "open",
}

MOCK_PRS = [
    {
        "number": 5,
        "title": "docs(contributing): add pre-commit install step to CONTRIBUTING.md",
        "body": (
            "Resolves #2\n\n"
            "Added pre-commit install instructions.\n\n"
            "Devin session: https://app.devin.ai/sessions/7afab35ce90f440681eb7a304456ccfb"
        ),
        "html_url": "https://github.com/sahil-joshii/superset/pull/5",
        "head": {"ref": "devin/issue-2"},
        "state": "open",
        "changed_files": 1,
        "additions": 5,
        "deletions": 0,
    },
    {
        "number": 6,
        "title": "test(utils): add unit tests for datetime_to_epoch",
        "body": (
            "Resolves #3\n\n"
            "5 passed in 0.64s\n\n"
            "Devin session: https://app.devin.ai/sessions/767e3ba32a4f4583a8b507f633d18bd6"
        ),
        "html_url": "https://github.com/sahil-joshii/superset/pull/6",
        "head": {"ref": "devin/issue-3"},
        "state": "open",
        "changed_files": 1,
        "additions": 53,
        "deletions": 0,
    },
    {
        "number": 8,
        "title": "fix(deps): bump PyJWT 2.12.0 → 2.13.0 to fix 5 CVEs",
        "body": (
            "Resolves #7\n\n"
            "pip-audit shows no remaining PyJWT findings.\n\n"
            "Devin session: https://app.devin.ai/sessions/ce28192fa3c7485da3613b3cf1f82cae"
        ),
        "html_url": "https://github.com/sahil-joshii/superset/pull/8",
        "head": {"ref": "devin/issue-7"},
        "state": "open",
        "changed_files": 1,
        "additions": 1,
        "deletions": 1,
    },
]


def _mock_gh_get(url, headers=None, params=None, timeout=None):
    """Return mock GitHub API responses based on the URL (4 core issues)."""
    resp = MagicMock(spec=httpx.Response)
    resp.links = {}

    if "/issues" in url and "/comments" not in url:
        resp.json.return_value = MOCK_ISSUES
    elif "/pulls" in url:
        resp.json.return_value = MOCK_PRS
    else:
        resp.json.return_value = []

    resp.raise_for_status = MagicMock()
    return resp


def _mock_gh_get_with_extras(url, headers=None, params=None, timeout=None):
    """Mock that includes duplicate #1 and superseded #99."""
    resp = MagicMock(spec=httpx.Response)
    resp.links = {}

    if "/issues" in url and "/comments" not in url:
        resp.json.return_value = MOCK_ISSUES + [
            MOCK_ISSUE_DUPLICATE, MOCK_ISSUE_SUPERSEDED
        ]
    elif "/pulls" in url:
        resp.json.return_value = MOCK_PRS
    else:
        resp.json.return_value = []

    resp.raise_for_status = MagicMock()
    return resp


def test_sync_creates_tasks(client, settings):
    """POST /sync/github should create 4 tasks from mocked GitHub data."""
    settings.github_token = "test-token"
    settings.target_repo_full_name = "sahil-joshii/superset"

    with patch("app.github_sync.httpx.get", side_effect=_mock_gh_get):
        resp = client.post("/sync/github")

    assert resp.status_code == 200
    data = resp.json()
    assert data["issues_found"] == 4
    assert data["prs_mapped"] == 3
    assert data["tasks_created"] == 4


def test_sync_excludes_superseded_labels(client, settings):
    """Issues with 'superseded' label should be excluded from sync."""
    settings.github_token = "test-token"
    settings.target_repo_full_name = "sahil-joshii/superset"

    with patch("app.github_sync.httpx.get", side_effect=_mock_gh_get_with_extras):
        resp = client.post("/sync/github")

    data = resp.json()
    # #99 has 'superseded' label, #1 is deduped (same title as #2, lower number)
    assert data["issues_excluded"] == 2
    assert data["issues_found"] == 4  # only the 4 core issues
    assert data["tasks_created"] == 4


def test_sync_deduplicates_by_title(client, settings):
    """Duplicate issue #1 (same title as #2) should be excluded."""
    settings.github_token = "test-token"
    settings.target_repo_full_name = "sahil-joshii/superset"

    with patch("app.github_sync.httpx.get", side_effect=_mock_gh_get_with_extras):
        client.post("/sync/github")

    report = client.get("/report").json()
    issue_numbers = [t["issue_url"].split("/")[-1] for t in report["tasks"]]
    assert "1" not in issue_numbers  # #1 deduped in favor of #2
    assert "2" in issue_numbers
    assert "99" not in issue_numbers  # #99 excluded by label


def test_sync_maps_issue2_to_pr5(client, settings):
    """Issue #2 should map to PR #5 (docs)."""
    settings.github_token = "test-token"
    settings.target_repo_full_name = "sahil-joshii/superset"

    with patch("app.github_sync.httpx.get", side_effect=_mock_gh_get):
        client.post("/sync/github")

    report = client.get("/report").json()
    docs_tasks = [t for t in report["tasks"] if t["issue_url"].endswith("/issues/2")]
    assert len(docs_tasks) == 1
    assert docs_tasks[0]["pr_url"].endswith("/pull/5")
    assert docs_tasks[0]["triage_decision"] == "AUTO_FIX"


def test_sync_maps_issue3_to_pr6(client, settings):
    """Issue #3 should map to PR #6 (tests)."""
    settings.github_token = "test-token"
    settings.target_repo_full_name = "sahil-joshii/superset"

    with patch("app.github_sync.httpx.get", side_effect=_mock_gh_get):
        client.post("/sync/github")

    report = client.get("/report").json()
    test_tasks = [t for t in report["tasks"] if t["issue_url"].endswith("/issues/3")]
    assert len(test_tasks) == 1
    assert test_tasks[0]["pr_url"].endswith("/pull/6")
    assert test_tasks[0]["triage_decision"] == "AUTO_FIX"


def test_sync_maps_issue7_to_pr8_preflight(client, settings):
    """Issue #7 should map to PR #8 with HUMAN_APPROVED_AFTER_PREFLIGHT."""
    settings.github_token = "test-token"
    settings.target_repo_full_name = "sahil-joshii/superset"

    with patch("app.github_sync.httpx.get", side_effect=_mock_gh_get):
        client.post("/sync/github")

    report = client.get("/report").json()
    sec_tasks = [t for t in report["tasks"] if t["issue_url"].endswith("/issues/7")]
    assert len(sec_tasks) == 1
    sec = sec_tasks[0]
    assert sec["pr_url"].endswith("/pull/8")
    assert sec["triage_decision"] == "HUMAN_APPROVED_AFTER_PREFLIGHT"
    assert sec["status"] == "completed"
    assert sec["devin_session_url"] is not None


def test_sync_issue4_needs_human(client, settings):
    """Issue #4 should remain NEEDS_HUMAN with no session/PR."""
    settings.github_token = "test-token"
    settings.target_repo_full_name = "sahil-joshii/superset"

    with patch("app.github_sync.httpx.get", side_effect=_mock_gh_get):
        client.post("/sync/github")

    report = client.get("/report").json()
    amb_tasks = [t for t in report["tasks"] if t["issue_url"].endswith("/issues/4")]
    assert len(amb_tasks) == 1
    amb = amb_tasks[0]
    assert amb["triage_decision"] == "NEEDS_HUMAN_APPROVAL"
    assert amb["status"] == "needs_human"
    assert amb["pr_url"] is None
    assert amb["devin_session_url"] is None


def test_sync_report_counts(client, settings):
    """After sync, report should show 3 PRs, 3 sessions, correct counts."""
    settings.github_token = "test-token"
    settings.target_repo_full_name = "sahil-joshii/superset"

    with patch("app.github_sync.httpx.get", side_effect=_mock_gh_get):
        client.post("/sync/github")

    r = client.get("/report").json()
    assert r["issues_triaged"] == 4
    assert r["auto_approved"] == 2
    assert r["human_approved_after_preflight"] == 1
    assert r["needs_human"] == 1
    assert r["rejected"] == 0
    assert r["sessions_started"] == 3
    assert r["prs_opened"] == 3
    assert r["high_risk_autonomous_changes"] == 0


def test_sync_dashboard_shows_all_lanes(client, settings):
    """Dashboard should show all 4 lanes after sync."""
    settings.github_token = "test-token"
    settings.target_repo_full_name = "sahil-joshii/superset"

    with patch("app.github_sync.httpx.get", side_effect=_mock_gh_get):
        client.post("/sync/github")

    resp = client.get("/dashboard")
    assert resp.status_code == 200
    body = resp.text

    # All lanes should appear
    assert "Document pre-commit" in body
    assert "unit tests" in body or "datetime_to_epoch" in body
    assert "PyJWT" in body or "Security" in body
    assert "Improve clarity" in body or "error message" in body

    # Decision badges
    assert "Auto Fix" in body
    assert "Preflight Approved" in body
    assert "Needs Human" in body


def test_sync_is_idempotent(client, settings):
    """Running sync twice should not duplicate tasks."""
    settings.github_token = "test-token"
    settings.target_repo_full_name = "sahil-joshii/superset"

    with patch("app.github_sync.httpx.get", side_effect=_mock_gh_get):
        r1 = client.post("/sync/github").json()
        r2 = client.post("/sync/github").json()

    assert r1["tasks_created"] == 4
    assert r2["tasks_created"] == 0
    assert r2["tasks_updated"] == 4

    report = client.get("/report").json()
    assert report["issues_triaged"] == 4


def test_sync_extracts_devin_sessions(client, settings):
    """Sync should extract Devin session URLs from PR bodies."""
    settings.github_token = "test-token"
    settings.target_repo_full_name = "sahil-joshii/superset"

    with patch("app.github_sync.httpx.get", side_effect=_mock_gh_get):
        client.post("/sync/github")

    report = client.get("/report").json()
    sessions = [t["devin_session_url"] for t in report["tasks"] if t["devin_session_url"]]
    assert len(sessions) == 3
    for url in sessions:
        assert "app.devin.ai/sessions/" in url


def test_sync_requires_token(client, settings):
    """Sync should fail if no GITHUB_TOKEN is configured."""
    settings.github_token = ""
    settings.target_repo_full_name = "sahil-joshii/superset"

    resp = client.post("/sync/github")
    assert resp.status_code == 400


def test_sync_requires_repo(client, settings):
    """Sync should fail if no TARGET_REPO_FULL_NAME is configured."""
    settings.github_token = "test-token"
    settings.target_repo_full_name = ""

    resp = client.post("/sync/github")
    assert resp.status_code == 400
