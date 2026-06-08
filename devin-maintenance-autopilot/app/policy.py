"""Deterministic triage policy: classify issues by risk before dispatching to Devin.

Every issue is scored on simple, auditable signals — no LLM classifier. The
decision tree is intentionally conservative: when in doubt, escalate to a human.

Policy version is bumped whenever the rules change, so every triage decision
is traceable to the exact ruleset that produced it.
"""

from __future__ import annotations

import enum
import re
from dataclasses import dataclass, field

POLICY_VERSION = "1.0.0"


class TriageDecision(str, enum.Enum):
    AUTO_FIX = "AUTO_FIX"
    NEEDS_HUMAN_APPROVAL = "NEEDS_HUMAN_APPROVAL"
    REJECT_TOO_RISKY = "REJECT_TOO_RISKY"
    HUMAN_APPROVED_AFTER_PREFLIGHT = "HUMAN_APPROVED_AFTER_PREFLIGHT"


class RiskLevel(str, enum.Enum):
    VERY_LOW = "very_low"
    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass(frozen=True)
class TriageResult:
    risk_score: int  # 0–100
    risk_level: RiskLevel
    decision: TriageDecision
    reasons: list[str]
    policy_version: str = POLICY_VERSION


# --- signal weights ---
LOW_RISK_LABELS = {
    "documentation": -15,
    "docs": -15,
    "typo": -15,
    "readme": -10,
    "testing": -5,
    "test": -5,
    "good first issue": -5,
}

HIGH_RISK_LABELS = {
    "dependency": 10,
    "dependencies": 10,
    "config": 5,
    "infrastructure": 15,
    "security": 25,
    "auth": 20,
    "database": 20,
    "migration": 25,
    "breaking": 30,
    "breaking-change": 30,
}

HIGH_RISK_KEYWORDS = re.compile(
    r"\b(auth|security|payment|billing|database|migration|refactor|"
    r"breaking.?change|credential|secret|password|token|permission|"
    r"rbac|encrypt|decrypt|deploy|production|rollback)\b",
    re.IGNORECASE,
)

STRUCTURE_MARKERS = {
    "definition of done": -10,
    "expected outcome": -5,
    "suggested files": -8,
    "risk level": -5,
}


def _label_score(labels: list[str]) -> tuple[int, list[str]]:
    score = 0
    reasons: list[str] = []
    lower_labels = {l.lower() for l in labels}
    for label, weight in {**LOW_RISK_LABELS, **HIGH_RISK_LABELS}.items():
        if label in lower_labels:
            score += weight
            direction = "lowers" if weight < 0 else "raises"
            reasons.append(f"label '{label}' {direction} risk ({weight:+d})")
    return score, reasons


def _keyword_score(text: str) -> tuple[int, list[str]]:
    matches = set(HIGH_RISK_KEYWORDS.findall(text))
    if not matches:
        return 0, []
    penalty = len(matches) * 10
    return penalty, [f"high-risk keywords found: {', '.join(sorted(matches))} (+{penalty})"]


def _structure_score(body: str) -> tuple[int, list[str]]:
    score = 0
    reasons: list[str] = []
    lower_body = body.lower()
    for marker, weight in STRUCTURE_MARKERS.items():
        if marker in lower_body:
            score += weight
            reasons.append(f"'{marker}' present ({weight:+d})")
    return score, reasons


def _vagueness_score(body: str) -> tuple[int, list[str]]:
    stripped = body.strip()
    if not stripped:
        return 30, ["empty issue body (+30)"]
    if len(stripped) < 80:
        return 15, [f"very short issue body ({len(stripped)} chars) (+15)"]
    if len(stripped) < 200:
        return 5, [f"short issue body ({len(stripped)} chars) (+5)"]
    return 0, []


def triage(
    title: str,
    body: str,
    labels: list[str],
) -> TriageResult:
    """Score and classify an issue. Returns an auditable TriageResult."""
    base_score = 40  # neutral starting point
    all_reasons: list[str] = []

    for scorer in [
        lambda: _label_score(labels),
        lambda: _keyword_score(f"{title} {body}"),
        lambda: _structure_score(body),
        lambda: _vagueness_score(body),
    ]:
        delta, reasons = scorer()
        base_score += delta
        all_reasons.extend(reasons)

    score = max(0, min(100, base_score))

    if score <= 25:
        risk_level = RiskLevel.VERY_LOW
    elif score <= 40:
        risk_level = RiskLevel.LOW
    elif score <= 55:
        risk_level = RiskLevel.MODERATE
    elif score <= 75:
        risk_level = RiskLevel.HIGH
    else:
        risk_level = RiskLevel.CRITICAL

    if score <= 30:
        decision = TriageDecision.AUTO_FIX
    elif score <= 60:
        decision = TriageDecision.NEEDS_HUMAN_APPROVAL
    else:
        decision = TriageDecision.REJECT_TOO_RISKY

    return TriageResult(
        risk_score=score,
        risk_level=risk_level,
        decision=decision,
        reasons=all_reasons,
        policy_version=POLICY_VERSION,
    )
