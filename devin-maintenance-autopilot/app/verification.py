"""Generate a lightweight verification plan for each task.

The plan is a checklist of what should be true *after* Devin finishes. It gives
reviewers (human or automated) a concrete rubric instead of "looks okay."
"""

from __future__ import annotations


def _docs_plan(issue_number: int) -> list[str]:
    return [
        "Confirm documentation file(s) changed (e.g. CONTRIBUTING.md, README, docs/)",
        "Confirm no production code files changed",
        f"Confirm PR description references issue #{issue_number}",
        "Confirm markdown renders correctly (no broken links/formatting)",
    ]


def _test_plan(issue_number: int) -> list[str]:
    return [
        "Run the relevant unit test suite and confirm new tests pass",
        "Confirm no unrelated files changed",
        "Confirm new test covers at least happy path + one edge case",
        f"Confirm PR description references issue #{issue_number}",
        "Confirm no production behavior was modified",
    ]


def _ambiguous_plan(issue_number: int) -> list[str]:
    return [
        "Require human clarification before autonomous execution",
        f"Review issue #{issue_number} for sufficient specificity",
        "If Devin proceeded: verify change is minimal and narrowly scoped",
        "Confirm PR description states risk level and what was unclear",
    ]


def _default_plan(issue_number: int) -> list[str]:
    return [
        "Verify the change is minimal and scoped to the issue",
        "Confirm no unrelated files changed",
        f"Confirm PR references issue #{issue_number}",
        "Check that relevant tests/checks were run and documented",
        "Review risk level stated in PR description",
    ]


def generate_verification_plan(
    labels: list[str], title: str, body: str, issue_number: int
) -> list[str]:
    lower_labels = {l.lower() for l in labels}
    lower_title = title.lower()
    lower_body = body.lower()

    is_docs = bool(
        lower_labels & {"documentation", "docs", "readme"}
        or "contributing" in lower_title
        or "readme" in lower_title
        or "docstring" in lower_title
    )
    is_test = bool(
        lower_labels & {"testing", "test"}
        or "test" in lower_title
        or "unit test" in lower_body
    )

    if is_docs:
        return _docs_plan(issue_number)
    if is_test:
        return _test_plan(issue_number)

    # Check for ambiguity signals
    if len(body.strip()) < 100 and "definition of done" not in lower_body:
        return _ambiguous_plan(issue_number)

    return _default_plan(issue_number)
