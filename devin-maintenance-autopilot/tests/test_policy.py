from app.policy import TriageDecision, RiskLevel, triage


def test_docs_issue_auto_fix():
    """Issue #2 scenario: documentation-only, well-structured → AUTO_FIX."""
    result = triage(
        title="Document the pre-commit install step in CONTRIBUTING",
        body=(
            "## Problem\nCONTRIBUTING guide missing step.\n"
            "## Expected outcome\nAdd pre-commit install step.\n"
            "## Suggested files to inspect\nCONTRIBUTING.md\n"
            "## Definition of done\nDocs include the step.\n"
            "## Risk level\nVery low."
        ),
        labels=["devin-ready", "documentation"],
    )
    assert result.decision == TriageDecision.AUTO_FIX
    assert result.risk_level in {RiskLevel.VERY_LOW, RiskLevel.LOW}
    assert result.risk_score <= 30


def test_test_issue_needs_approval_or_auto():
    """Issue #3 scenario: testing label, moderate structure → low risk."""
    result = triage(
        title="Add unit tests for a small pure utility function",
        body=(
            "## Problem\nLow coverage on helpers.\n"
            "## Expected outcome\nNew tests.\n"
            "## Suggested files to inspect\nsuperset/utils/\n"
            "## Definition of done\nTests pass.\n"
            "## Risk level\nLow."
        ),
        labels=["devin-ready", "testing"],
    )
    assert result.decision in {
        TriageDecision.AUTO_FIX,
        TriageDecision.NEEDS_HUMAN_APPROVAL,
    }
    assert result.risk_score <= 55


def test_ambiguous_issue_needs_human():
    """Issue #4 scenario: structured body but vague target — no exact file/function."""
    result = triage(
        title="Improve clarity of one user-facing error message or docstring",
        body=(
            "## Problem\n"
            "Some error messages / docstrings are terse and don't tell the user "
            "how to recover. A single clearer message improves the experience.\n"
            "## Expected outcome\n"
            "Improve exactly one user-facing error message or a single public "
            "function's docstring to be clearer.\n"
            "## Suggested files to inspect\n"
            "- Grep for a `raise ValueError(...)` with a terse message\n"
            "- Or a thin docstring on a public utility\n"
            "## Definition of done\n"
            "- One clearer message or docstring\n"
            "- No production code behavior changes"
        ),
        labels=["devin-ready"],
    )
    assert result.decision == TriageDecision.NEEDS_HUMAN_APPROVAL
    assert result.risk_score > 30


def test_high_risk_keywords_escalate():
    result = triage(
        title="Refactor authentication middleware",
        body="Needs security review. Database migration required.",
        labels=["devin-ready", "security"],
    )
    assert result.decision in {
        TriageDecision.NEEDS_HUMAN_APPROVAL,
        TriageDecision.REJECT_TOO_RISKY,
    }
    assert result.risk_score > 50


def test_empty_body_penalized():
    result = triage(title="Fix something", body="", labels=["devin-ready"])
    assert result.risk_score >= 50


def test_policy_version_present():
    result = triage(title="t", body="b", labels=[])
    assert result.policy_version == "1.0.0"
