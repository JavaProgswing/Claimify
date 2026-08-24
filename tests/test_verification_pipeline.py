import unittest

from app.config import Settings
from app.schemas import EvidencePassage, EvidenceStance, RetrieveResponse, Verdict
from app.services.nli import NLIPrediction
from app.services.verification_pipeline import VerificationPipeline


class FakeRetrieval:
    def __init__(self, evidence: list[EvidencePassage]) -> None:
        self.evidence = evidence

    def retrieve(self, claim: str) -> RetrieveResponse:
        return RetrieveResponse(
            claim=claim,
            searched_results=len(self.evidence),
            scraped_pages=len(self.evidence),
            candidates=[],
            evidence=self.evidence,
        )


class FakeClassifier:
    model_name = "fake-nli"

    def __init__(self, predictions: list[NLIPrediction]) -> None:
        self.predictions = iter(predictions)

    def classify(self, evidence: str, claim: str) -> NLIPrediction:
        return next(self.predictions)


def passage(url: str, text: str = "Evidence text") -> EvidencePassage:
    return EvidencePassage(
        source_title=url,
        source_url=url,
        source_tier=1,
        authority_score=0.9,
        text=text,
        relevance_score=0.8,
    )


def prediction(stance: EvidenceStance, confidence: float = 0.9) -> NLIPrediction:
    remainder = round((1.0 - confidence) / 2, 4)
    probabilities = {
        EvidenceStance.SUPPORTED: remainder,
        EvidenceStance.CONTRADICTED: remainder,
        EvidenceStance.INSUFFICIENT: remainder,
    }
    probabilities[stance] = confidence
    return NLIPrediction(
        stance=stance,
        confidence=confidence,
        supported=probabilities[EvidenceStance.SUPPORTED],
        contradicted=probabilities[EvidenceStance.CONTRADICTED],
        insufficient=probabilities[EvidenceStance.INSUFFICIENT],
    )


class VerificationPipelineTests(unittest.TestCase):
    def make_pipeline(
        self,
        urls: list[str],
        predictions: list[NLIPrediction],
    ) -> VerificationPipeline:
        settings = Settings(
            firecrawl_api_key="fc-test",
            verdict_min_score=0.1,
            verdict_dispute_ratio=0.7,
        )
        return VerificationPipeline(
            retrieval=FakeRetrieval([passage(url) for url in urls]),
            classifier=FakeClassifier(predictions),
            settings=settings,
        )

    def test_supported_verdict(self) -> None:
        pipeline = self.make_pipeline(
            ["https://python.org/a", "https://gvanrossum.github.io/"],
            [
                prediction(EvidenceStance.SUPPORTED, 0.92),
                prediction(EvidenceStance.SUPPORTED, 0.88),
            ],
        )

        result = pipeline.verify("Python was created by Guido van Rossum.")

        self.assertEqual(result.verdict, Verdict.SUPPORTED)
        self.assertEqual(result.independent_sources, 2)
        self.assertGreater(result.confidence, 0.85)

    def test_contradicted_verdict(self) -> None:
        pipeline = self.make_pipeline(
            ["https://python.org/a", "https://example.edu/b"],
            [
                prediction(EvidenceStance.CONTRADICTED, 0.91),
                prediction(EvidenceStance.CONTRADICTED, 0.84),
            ],
        )

        result = pipeline.verify("Python was created by James Gosling.")

        self.assertEqual(result.verdict, Verdict.CONTRADICTED)

    def test_balanced_conflict_is_disputed(self) -> None:
        pipeline = self.make_pipeline(
            ["https://source-one.example/a", "https://source-two.example/b"],
            [
                prediction(EvidenceStance.SUPPORTED, 0.9),
                prediction(EvidenceStance.CONTRADICTED, 0.9),
            ],
        )

        result = pipeline.verify("A disputed claim.")

        self.assertEqual(result.verdict, Verdict.DISPUTED)

    def test_neutral_evidence_is_insufficient(self) -> None:
        pipeline = self.make_pipeline(
            ["https://source-one.example/a"],
            [prediction(EvidenceStance.INSUFFICIENT, 0.95)],
        )

        result = pipeline.verify("An unsupported claim.")

        self.assertEqual(result.verdict, Verdict.INSUFFICIENT)
        self.assertGreater(result.confidence, 0.9)

    def test_nli_uses_focused_source_attributed_excerpt(self) -> None:
        raw = (
            "Contact details and unrelated biography.\n\n"
            "I am the creator of the Python programming language.\n\n"
            "More unrelated text about retirement."
        )
        evidence = EvidencePassage(
            source_title="Guido van Rossum",
            source_url="https://gvanrossum.github.io/",
            source_tier=1,
            authority_score=1.0,
            text=raw,
            relevance_score=0.8,
        )

        focused = VerificationPipeline._focus_evidence(
            "Python was created by Guido van Rossum.",
            evidence,
        )

        self.assertEqual(
            focused,
            "Source: Guido van Rossum.\n"
            "I am the creator of the Python programming language.",
        )

    def test_reference_excerpt_removes_navigation_trail(self) -> None:
        raw = (
            "\u00b7 The RBI Museum \u00b7 RBI Monetary Museum \u00b7 Currency Museum "
            "\u00b7 History \u00b7 Sitemap \u00b7 Home \u00b7 Organisation and Functions "
            "\u00b7 Establishment \u00b7 The Reserve Bank of India was established "
            "on April 1, 1935, in accordance with the Reserve Bank of India Act, 1934."
        )
        evidence = EvidencePassage(
            source_title="Reserve Bank of India",
            source_url="https://www.rbi.org.in/commonperson/English/Scripts/Organisation.aspx",
            source_tier=1,
            authority_score=1.0,
            text=raw,
            relevance_score=0.8,
        )

        excerpt = VerificationPipeline._reference_excerpt(
            "The Reserve Bank of India was established on April 1, 1935.",
            evidence,
        )

        self.assertIn("established on April 1, 1935", excerpt)
        self.assertNotIn("RBI Museum", excerpt)

    def test_same_domain_counts_once(self) -> None:
        pipeline = self.make_pipeline(
            ["https://example.com/a", "https://www.example.com/b"],
            [
                prediction(EvidenceStance.SUPPORTED, 0.95),
                prediction(EvidenceStance.CONTRADICTED, 0.75),
            ],
        )

        result = pipeline.verify("A claim.")

        self.assertEqual(result.independent_sources, 1)
        self.assertEqual(result.verdict, Verdict.SUPPORTED)
        self.assertEqual(sum(item.used_in_verdict for item in result.evidence), 1)

    def test_decisive_passage_beats_neutral_passage_from_same_domain(self) -> None:
        pipeline = self.make_pipeline(
            ["https://example.com/neutral", "https://example.com/support"],
            [
                prediction(EvidenceStance.INSUFFICIENT, 0.99),
                prediction(EvidenceStance.SUPPORTED, 0.85),
            ],
        )

        result = pipeline.verify("A claim.")

        self.assertEqual(result.independent_sources, 1)
        self.assertEqual(result.verdict, Verdict.SUPPORTED)
        self.assertFalse(result.evidence[0].used_in_verdict)
        self.assertTrue(result.evidence[1].used_in_verdict)


if __name__ == "__main__":
    unittest.main()
