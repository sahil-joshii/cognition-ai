from app.eligibility import check_issue_event
from app.schemas import GitHubIssueEvent, GitHubIssue, GitHubLabel, GitHubRepo


def _event(action="labeled", labels=("devin-ready",), is_pr=False):
    return GitHubIssueEvent(
        action=action,
        issue=GitHubIssue(
            number=1,
            title="t",
            body="b",
            labels=[GitHubLabel(name=name) for name in labels],
            pull_request={"url": "x"} if is_pr else None,
        ),
        repository=GitHubRepo(full_name="o/r"),
    )


def test_eligible_when_labeled_devin_ready():
    assert check_issue_event(_event(), "devin-ready").eligible


def test_not_eligible_without_label():
    res = check_issue_event(_event(labels=("bug",)), "devin-ready")
    assert not res.eligible
    assert "missing required label" in res.reason


def test_not_eligible_for_ignored_action():
    res = check_issue_event(_event(action="closed"), "devin-ready")
    assert not res.eligible


def test_not_eligible_for_pull_request():
    res = check_issue_event(_event(is_pr=True), "devin-ready")
    assert not res.eligible
    assert "pull request" in res.reason


def test_opened_action_eligible():
    assert check_issue_event(_event(action="opened"), "devin-ready").eligible
