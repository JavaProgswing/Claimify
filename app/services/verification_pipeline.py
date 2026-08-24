from collections import Counter
from typing import Protocol

from app.config import Settings
from app.schemas import (
    EvidenceAssessment,
    EvidenceStance,
    NLIProbabilities,
    Verdict,
    VerificationScores,
    VerifyResponse,
)
from app.services.nli import NLIPrediction
from app.services.retrieval_pipeline import RetrievalPipeline
from app.source_policy import normalize_domain


class NLIClassifier(Protocol):
    model_name: str

    def classify(self, evidence: str, claim: str) -> NLIPrediction: ...


class VerificationPipeline:
    def __init__(
        self,
        retrieval: RetrievalPipeline,
        classifier: NLIClassifier,
        settings: Settings,
    ) -> None:
        self.retrieval = retrieval
        self.classifier = classifier
        self.settings = settings

    def verify(self, claim: str) -> VerifyResponse:
        retrieval = self.retrieval.retrieve(claim)
        assessments = [
            self._assess(retrieval.claim, passage)
            for passage in retrieval.evidence
        ]
        independent = self._select_independent_sources(assessments)
        verdict, confidence, scores = self._aggregate(independent)
        counts = Counter(item.stance for item in independent)
        summary = self._summary(verdict, counts, len(independent))

        return VerifyResponse(
            claim=retrieval.claim,
            verdict=verdict,
            confidence=confidence,
            summary=summary,
            scores=scores,
            model=self.classifier.model_name,
            searched_results=retrieval.searched_results,
            scraped_pages=retrieval.scraped_pages,
            independent_sources=len(independent),
            candidates=retrieval.candidates,
            evidence=assessments,
            warnings=retrieval.warnings,
        )

    def _assess(self, claim: str, passage) -> EvidenceAssessment:
        prediction = self.classifier.classify(passage.text, claim)
        quality_weight = max(
            0.05,
            passage.authority_score * max(passage.relevance_score, 0.05),
        )
        contribution = round(prediction.confidence * quality_weight, 4)
        return EvidenceAssessment(
            **passage.model_dump(),
            stance=prediction.stance,
            nli_confidence=prediction.confidence,
            probabilities=NLIProbabilities(
                supported=prediction.supported,
                contradicted=prediction.contradicted,
                insufficient=prediction.insufficient,
            ),
            contribution=contribution,
            used_in_verdict=False,
        )

    @staticmethod
    def _select_independent_sources(
        assessments: list[EvidenceAssessment],
    ) -> list[EvidenceAssessment]:
        by_domain: dict[str, EvidenceAssessment] = {}
        for assessment in assessments:
            domain = normalize_domain(str(assessment.source_url))
            current = by_domain.get(domain)
            if current is None or VerificationPipeline._prefer_assessment(
                assessment, current
            ):
                by_domain[domain] = assessment

        independent = list(by_domain.values())
        for assessment in independent:
            assessment.used_in_verdict = True
        return independent

    @staticmethod
    def _prefer_assessment(
        candidate: EvidenceAssessment,
        current: EvidenceAssessment,
    ) -> bool:
        """Prefer claim-bearing evidence over a higher-confidence neutral chunk."""
        candidate_decisive = candidate.stance is not EvidenceStance.INSUFFICIENT
        current_decisive = current.stance is not EvidenceStance.INSUFFICIENT
        if candidate_decisive != current_decisive:
            return candidate_decisive
        return candidate.contribution > current.contribution

    def _aggregate(
        self,
        assessments: list[EvidenceAssessment],
    ) -> tuple[Verdict, float, VerificationScores]:
        totals = {
            EvidenceStance.SUPPORTED: 0.0,
            EvidenceStance.CONTRADICTED: 0.0,
            EvidenceStance.INSUFFICIENT: 0.0,
        }
        total_quality = 0.0
        for assessment in assessments:
            totals[assessment.stance] += assessment.contribution
            total_quality += assessment.contribution / max(assessment.nli_confidence, 1e-6)

        support = totals[EvidenceStance.SUPPORTED]
        contradiction = totals[EvidenceStance.CONTRADICTED]
        insufficient = totals[EvidenceStance.INSUFFICIENT]
        scores = VerificationScores(
            support=round(support, 4),
            contradiction=round(contradiction, 4),
            insufficient=round(insufficient, 4),
        )

        strongest = max(support, contradiction)
        weakest = min(support, contradiction)
        if not assessments or strongest < self.settings.verdict_min_score:
            confidence = insufficient / total_quality if total_quality else 0.0
            return Verdict.INSUFFICIENT, round(min(confidence, 1.0), 4), scores

        conflict_ratio = weakest / strongest if strongest else 0.0
        if (
            weakest >= self.settings.verdict_min_score
            and conflict_ratio >= self.settings.verdict_dispute_ratio
        ):
            decisive = support + contradiction
            confidence = (decisive / total_quality) * conflict_ratio if total_quality else 0.0
            return Verdict.DISPUTED, round(min(confidence, 1.0), 4), scores

        if support > contradiction:
            confidence = support / total_quality if total_quality else 0.0
            return Verdict.SUPPORTED, round(min(confidence, 1.0), 4), scores

        confidence = contradiction / total_quality if total_quality else 0.0
        return Verdict.CONTRADICTED, round(min(confidence, 1.0), 4), scores

    @staticmethod
    def _summary(verdict: Verdict, counts: Counter, source_count: int) -> str:
        supported = counts[EvidenceStance.SUPPORTED]
        contradicted = counts[EvidenceStance.CONTRADICTED]
        insufficient = counts[EvidenceStance.INSUFFICIENT]
        if verdict is Verdict.SUPPORTED:
            return f"{supported} of {source_count} independent sources support this claim."
        if verdict is Verdict.CONTRADICTED:
            return f"{contradicted} of {source_count} independent sources contradict this claim."
        if verdict is Verdict.DISPUTED:
            return (
                f"Independent sources conflict: {supported} support and "
                f"{contradicted} contradict the claim."
            )
        return (
            f"Evidence is insufficient: {insufficient} of {source_count} "
            "sources are neutral or inconclusive."
        )
