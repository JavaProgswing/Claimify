import unittest

from app.source_policy import get_source_policy


class SourcePolicyTests(unittest.TestCase):
    def test_guido_site_is_primary(self) -> None:
        policy = get_source_policy("https://gvanrossum.github.io/")

        self.assertEqual(policy.tier, 1)
        self.assertEqual(policy.authority, 1.0)
        self.assertTrue(policy.primary)

    def test_academic_site_is_not_automatically_primary(self) -> None:
        policy = get_source_policy("https://ospo.gwu.edu/python-history")

        self.assertEqual(policy.tier, 2)
        self.assertFalse(policy.primary)


if __name__ == "__main__":
    unittest.main()
