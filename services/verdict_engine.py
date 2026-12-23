"""Combines the individual detector votes into one overall verdict (Strategy: weighted soft voting)."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from config import Config
from detectors.base import DetectorResult, DetectorStatus, VerdictLevel

# Detectors whose positive finding is direct evidence (e.g. a generator tag in the file).
EVIDENCE_DETECTORS = frozenset({"metadata_ai_detector"})
# Classical (non-AI) forgery detectors, e.g. US-2 copy-move analysis.
FORENSICS_CATEGORY = "forensics"

VERDICT_TEXT = {
    VerdictLevel.AI_DETECTED: (
        "Yapay Zekâ Üretimi / Sahte Olabilir",
        "Analiz modüllerinin ağırlıklı oylaması görselin yapay zekâ ile üretildiğine "
        "veya manipüle edildiğine işaret ediyor.",
    ),
    VerdictLevel.SUSPICIOUS: (
        "Şüpheli Bulgular Var",
        "Bazı modüller üretim izi buldu ancak kanıtlar kesin değil. Görseli kaynağıyla birlikte değerlendirin.",
    ),
    VerdictLevel.CLEAN: (
        "Gerçek Görünüyor",
        "Aktif modüller yapay zekâ üretimine veya sahteciliğe işaret eden belirgin bir iz bulmadı.",
    ),
    VerdictLevel.UNAVAILABLE: (
        "Değerlendirme Yapılamadı",
        "Özgünlük hakkında oy verebilecek aktif modül bulunamadı. Model ağırlıklarını kontrol edin.",
    ),
}


class VerdictEngine:
    """Weighted average of authenticity scores; explicit metadata evidence overrides the average."""

    def __init__(self, weights: Mapping[str, float] | None = None) -> None:
        self.weights = dict(weights if weights is not None else Config.VERDICT_WEIGHTS)

    def combine(self, results: list[DetectorResult]) -> dict[str, Any]:
        completed = [r for r in results if r.status == DetectorStatus.COMPLETED]
        votes = self._votes(completed)
        probability = self._weighted_mean(votes)
        evidence = self._metadata_evidence(completed)

        if evidence is not None:
            # A generator signature in the file is direct evidence and wins over statistical votes.
            probability = max(probability or 0.0, evidence.confidence or 0.9)
            verdict = VerdictLevel.AI_DETECTED
        else:
            verdict = self._statistical_verdict(probability, completed)

        label, description = VERDICT_TEXT[verdict]
        return {
            "verdict": verdict.value,
            "label": label,
            "description": description,
            "ai_probability": None if probability is None else round(probability, 4),
            "votes": [
                {"detector_id": r.detector_id, "name": r.name, "score": r.score, "weight": self.weights[r.detector_id]}
                for r in votes
            ],
            "metadata_evidence": evidence is not None,
        }

    def _votes(self, completed: list[DetectorResult]) -> list[DetectorResult]:
        return [r for r in completed if r.score is not None and self.weights.get(r.detector_id, 0) > 0]

    def _weighted_mean(self, votes: list[DetectorResult]) -> float | None:
        if not votes:
            return None
        total_weight = sum(self.weights[r.detector_id] for r in votes)
        return sum(self.weights[r.detector_id] * r.score for r in votes) / total_weight

    @staticmethod
    def _metadata_evidence(completed: list[DetectorResult]) -> DetectorResult | None:
        return next(
            (r for r in completed if r.detector_id in EVIDENCE_DETECTORS and r.verdict == VerdictLevel.AI_DETECTED),
            None,
        )

    def _statistical_verdict(self, probability: float | None, completed: list[DetectorResult]) -> VerdictLevel:
        """Verdict from the averaged score; any suspicious AI module lifts a 'clean' result to 'suspicious'."""
        if not completed:
            return VerdictLevel.UNAVAILABLE
        verdict = VerdictLevel.CLEAN if probability is None else self._verdict_for(probability)
        any_suspicious = any(
            r.verdict == VerdictLevel.SUSPICIOUS for r in completed if r.category == "ai_detection"
        )
        if verdict == VerdictLevel.CLEAN and (any_suspicious or self._has_forgery_evidence(completed)):
            return VerdictLevel.SUSPICIOUS
        return verdict

    @staticmethod
    def _has_forgery_evidence(completed: list[DetectorResult]) -> bool:
        """US-2: a copy-move region found by classical forensics is concrete evidence of manipulation,
        even when the AI-generation models (which look for synthetic images) vote low."""
        flagged = (VerdictLevel.SUSPICIOUS, VerdictLevel.AI_DETECTED)
        return any(r.verdict in flagged for r in completed if r.category == FORENSICS_CATEGORY)

    @staticmethod
    def _verdict_for(probability: float) -> VerdictLevel:
        if probability >= Config.AI_THRESHOLD_DETECTED:
            return VerdictLevel.AI_DETECTED
        if probability >= Config.AI_THRESHOLD_SUSPICIOUS:
            return VerdictLevel.SUSPICIOUS
        return VerdictLevel.CLEAN
