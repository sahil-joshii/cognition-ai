# Proposed `devin-ready` issues for the Superset fork

These are small, safe, agent-friendly maintenance tasks to seed the demo. Create
them in `sahil-joshii/superset` and apply the **`devin-ready`** label. (A helper
script to create all three is at `scripts/seed_superset_issues.sh`.)

> Selection criteria: documentation clarity, tiny test coverage, minor message
> improvements. **Avoided:** architecture changes, dependency upgrades, vague
> bugs, anything needing product judgment or heavy credits.

---

## Issue 1 — Documentation clarity (Risk: very low)

**Title:** Document the `pre-commit install` step in CONTRIBUTING

**Problem.** The contributor guide explains how to set up the dev environment but
does not call out running `pre-commit install`. New contributors hit hook failures
on their first commit and don't know why.

**Expected outcome.** A short, explicit step (one or two sentences) added to the
contributing/setup docs telling contributors to run `pre-commit install` after
installing dependencies.

**Suggested files to inspect.** `CONTRIBUTING.md`, `docs/` setup pages,
`.pre-commit-config.yaml` (to confirm hooks exist).

**Definition of done.** Docs include the step; no code changes; renders correctly.

**Risk level.** Very low (docs only).

**Label:** `devin-ready`

---

## Issue 2 — Missing test coverage for a small utility (Risk: low)

**Title:** Add unit tests for a small pure utility function

**Problem.** Superset has small, pure helper functions in `superset/utils/` with
little or no direct unit-test coverage. Low coverage on simple helpers makes
refactors riskier than they need to be.

**Expected outcome.** Add focused unit tests for one small, pure utility function
(e.g. a helper in `superset/utils/`). Tests cover the happy path plus one or two
edge cases. No behavior changes to the function itself.

**Suggested files to inspect.** `superset/utils/` (pick one small pure function),
`tests/unit_tests/` for the existing test layout/conventions.

**Definition of done.** New tests pass locally; they target a single small
function; no production code changes required.

**Risk level.** Low (tests only).

**Label:** `devin-ready`

---

## Issue 3 — Minor error-message / docstring improvement (Risk: very low)

**Title:** Improve clarity of one user-facing error message or docstring

**Problem.** Some error messages / docstrings are terse and don't tell the user
how to recover. A single clearer message improves the developer/user experience.

**Expected outcome.** Improve exactly one user-facing error message or a single
public function's docstring to be clearer and more actionable. No control-flow
changes.

**Suggested files to inspect.** Grep for a `raise ValueError(...)` /
`raise SupersetException(...)` with a terse message, or a thin docstring on a
public utility.

**Definition of done.** One message/docstring improved; behavior unchanged; any
relevant tests still pass.

**Risk level.** Very low.

**Label:** `devin-ready`
