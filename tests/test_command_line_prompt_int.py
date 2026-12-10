"""prompt_int accepts only integers, the default, or None when allowed."""
import unittest
from unittest.mock import patch

from core_lib.helpers.shell_utils import prompt_int


class TestCommandLinePromptInt(unittest.TestCase):
    def test_returns_integer(self):
        with patch("builtins.input", return_value="42"):
            self.assertEqual(prompt_int("Count"), 42)

    def test_returns_negative_integer(self):
        with patch("builtins.input", return_value="-5"):
            self.assertEqual(prompt_int("Count"), -5)

    def test_returns_zero(self):
        with patch("builtins.input", return_value="0"):
            self.assertEqual(prompt_int("Count"), 0)

    def test_returns_default_on_empty(self):
        with patch("builtins.input", return_value=""):
            self.assertEqual(prompt_int("Count", default=10), 10)

    def test_returns_zero_default(self):
        with patch("builtins.input", return_value=""):
            self.assertEqual(prompt_int("Count", default=0), 0)

    def test_allow_none_returns_none_on_empty(self):
        with patch("builtins.input", return_value=""):
            self.assertIsNone(prompt_int("Count", allow_none=True))

    def test_retries_on_float_string(self):
        with patch("builtins.input", side_effect=["3.14", "7"]):
            self.assertEqual(prompt_int("Count"), 7)

    def test_retries_on_non_numeric(self):
        with patch("builtins.input", side_effect=["abc", "nope", "3"]):
            self.assertEqual(prompt_int("Count"), 3)

    def test_typed_value_overrides_default(self):
        with patch("builtins.input", return_value="99"):
            self.assertEqual(prompt_int("Count", default=1), 99)

    def test_rejects_hex_string(self):
        with patch("builtins.input", side_effect=["0x10", "16"]):
            self.assertEqual(prompt_int("Count"), 16)

    def test_rejects_float_with_decimal(self):
        with patch("builtins.input", side_effect=["3.14", "3"]):
            self.assertEqual(prompt_int("Count"), 3)

    def test_rejects_whitespace_only(self):
        with patch("builtins.input", side_effect=["   ", "5"]):
            self.assertEqual(prompt_int("Count"), 5)

    def test_very_large_number(self):
        with patch("builtins.input", return_value="999999999999999999999"):
            self.assertEqual(prompt_int("Count"), 999999999999999999999)
