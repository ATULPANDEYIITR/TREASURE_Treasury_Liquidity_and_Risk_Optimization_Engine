"""Startup configuration boundary tests."""

import os
import unittest
from unittest.mock import patch

from src.server import _bounded_environment_int


class BoundedEnvironmentSettingsTests(unittest.TestCase):
    def test_uses_default_when_setting_is_absent(self) -> None:
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(_bounded_environment_int("TREASURE_TEST_LIMIT", 2, 1, 8), 2)

    def test_accepts_integer_inside_range(self) -> None:
        with patch.dict(os.environ, {"TREASURE_TEST_LIMIT": "5"}, clear=True):
            self.assertEqual(_bounded_environment_int("TREASURE_TEST_LIMIT", 2, 1, 8), 5)

    def test_rejects_non_integer_setting(self) -> None:
        with patch.dict(os.environ, {"TREASURE_TEST_LIMIT": "fast"}, clear=True):
            with self.assertRaisesRegex(ValueError, "must be an integer"):
                _bounded_environment_int("TREASURE_TEST_LIMIT", 2, 1, 8)

    def test_rejects_out_of_range_setting(self) -> None:
        with patch.dict(os.environ, {"TREASURE_TEST_LIMIT": "9"}, clear=True):
            with self.assertRaisesRegex(ValueError, "must be between"):
                _bounded_environment_int("TREASURE_TEST_LIMIT", 2, 1, 8)


if __name__ == "__main__":
    unittest.main()
