"""Eligibility rules: decide whether an issue event should trigger Devin.

Kept intentionally tiny and pure so it is trivial to unit test and reason about.
"""

from __future__ import annotations

from dataclasses import dataclass

from .schemas import GitHubIssueEvent

# Issue actions we react to. We ignore everything else (edited, closed, ...).
ELIGIBLE_ACTIONS = {"opened", "labeled", "reopened"}


@dataclass(frozen=True)
class Eligibility:
    eligible: bool
    reason: str


def check_issue_event(event: GitHubIssueEvent, required_label: str) -> Eligibility:
    if event.issue.pull_request is not None:
        return Eligibility(False, "event is a pull request, not an issue")

    if event.action not in ELIGIBLE_ACTIONS:
        return Eligibility(False, f"action '{event.action}' is not eligible")

    label_names = {label.name for label in event.issue.labels}
    if required_label not in label_names:
        return Eligibility(
            False, f"issue is missing required label '{required_label}'"
        )

    return Eligibility(True, "eligible")
