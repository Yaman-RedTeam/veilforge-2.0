from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, IntEnum


class Severity(IntEnum):
    INFO = 0
    LOW = 1
    MEDIUM = 2
    HIGH = 3

    @property
    def label(self) -> str:
        return self.name.title()


class Confidence(str, Enum):
    CONFIRMED = "Confirmed"  # a structural fact read directly from the file
    LIKELY = "Likely"  # strong evidence that still needs interpretation
    INDICATIVE = "Indicative"  # statistical hint; false positives are common


CONFIRMED, SUSPECTED = "confirmed", "suspected"

VERDICT_CONFIRMED = "Hidden Data Detected"
VERDICT_SUSPECTED = "Potential Steganography Detected"
VERDICT_NONE = "No Suspicious Indicators Detected"


def verdict(findings: list[Finding]) -> str:
    """What the checks say about hidden content. Never a statement that a file is clean."""
    kinds = {f.hidden_data for f in findings}
    if CONFIRMED in kinds:
        return VERDICT_CONFIRMED
    return VERDICT_SUSPECTED if SUSPECTED in kinds else VERDICT_NONE


@dataclass(frozen=True)
class Finding:
    title: str
    severity: Severity
    confidence: Confidence
    evidence: str
    explanation: str
    hidden_data: str = ""  # CONFIRMED, SUSPECTED, or "" when unrelated to hidden content

    def to_dict(self) -> dict:
        return {
            "title": self.title,
            "severity": self.severity.label,
            "confidence": self.confidence.value,
            "evidence": self.evidence,
            "explanation": self.explanation,
        }


def risk_level(findings: list[Finding]) -> str:
    worst = max((f.severity for f in findings), default=Severity.INFO)
    return "No indicators found" if worst is Severity.INFO else f"{worst.label} indicators"
