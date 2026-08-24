import unittest

from app.schemas import EvidenceStance
from app.services.nli import LocalNLIClassifier, NLIModelError


class NLIClassifierTests(unittest.TestCase):
    def test_model_labels_are_mapped(self) -> None:
        self.assertEqual(
            LocalNLIClassifier._canonical_label("entailment"),
            EvidenceStance.SUPPORTED,
        )
        self.assertEqual(
            LocalNLIClassifier._canonical_label("contradiction"),
            EvidenceStance.CONTRADICTED,
        )
        self.assertEqual(
            LocalNLIClassifier._canonical_label("neutral"),
            EvidenceStance.INSUFFICIENT,
        )

    def test_unknown_label_is_rejected(self) -> None:
        with self.assertRaises(NLIModelError):
            LocalNLIClassifier._canonical_label("LABEL_0")


if __name__ == "__main__":
    unittest.main()
