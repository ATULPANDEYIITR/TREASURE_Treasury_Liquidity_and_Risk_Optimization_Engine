"""Application entry-point smoke tests."""

import unittest

from src import __version__
from src.models import TreasuryAssumptions


class ProjectSmokeTests(unittest.TestCase):
    def test_engine_version_is_available(self) -> None:
        self.assertEqual(__version__, "1.0.0")

    def test_default_assumptions_can_be_constructed(self) -> None:
        assumptions = TreasuryAssumptions.from_mapping({})
        self.assertGreater(assumptions.opening_cash, 0)


if __name__ == "__main__":
    unittest.main()
