import unittest

from app.services.text_relevance import evidence_relevance


class EvidenceRankingTests(unittest.TestCase):
    def test_direct_evidence_beats_external_links(self) -> None:
        claim = "Python was created by Guido van Rossum."
        direct = (
            "# Guido van Rossum\n\n"
            "I am the creator of the Python programming language. "
            "I created Python while at CWI."
        )
        boilerplate = (
            "## External links\n\n"
            "Guido van Rossum - History of Python - interviews and social profiles."
        )

        self.assertGreater(
            evidence_relevance(claim, direct),
            evidence_relevance(claim, boilerplate),
        )

    def test_unrelated_passage_scores_lower(self) -> None:
        claim = "Python was created by Guido van Rossum."
        supporting = "Guido van Rossum created the Python programming language."
        unrelated = "Microsoft hired a distinguished engineer in November 2020."

        self.assertGreater(
            evidence_relevance(claim, supporting),
            evidence_relevance(claim, unrelated),
        )


if __name__ == "__main__":
    unittest.main()
