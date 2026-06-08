"""Builds the Devin session prompt from issue context.

The orchestrator deliberately contains *no* remediation logic. It only packages
the issue into a standard, safe set of instructions and lets Devin do the work.
"""

from __future__ import annotations

PROMPT_TEMPLATE = """\
You are Devin, acting as an autonomous software engineer.

Repository:
{repo_url}

Task:
Resolve GitHub issue #{issue_number}: {issue_title}

Issue details:
{issue_body}

Instructions:
1. Work in the connected GitHub repository/fork.
2. Create a branch named `devin/issue-{issue_number}`.
3. Investigate the issue and make the smallest safe change.
4. Do not make unrelated changes.
5. Run the most relevant tests/checks you can reasonably run.
6. Commit the changes.
7. Open a pull request against the default branch.
8. In the PR description, include:
   - Summary
   - Tests run
   - Risk level
   - Link to issue #{issue_number}
9. Comment on the issue or PR with what changed.
10. If the task is ambiguous, unsafe, or too large, stop and explain what human \
input is needed.

Definition of done:
- The PR or final report clearly references issue #{issue_number}
- The change is minimal and reviewable
- Any tests/checks run are documented
"""


def repo_url_from_full_name(full_name: str) -> str:
    return f"https://github.com/{full_name}"


def build_prompt(
    *, repo_full_name: str, issue_number: int, issue_title: str, issue_body: str
) -> str:
    return PROMPT_TEMPLATE.format(
        repo_url=repo_url_from_full_name(repo_full_name),
        issue_number=issue_number,
        issue_title=issue_title,
        issue_body=(issue_body or "(no description provided)").strip(),
    )
