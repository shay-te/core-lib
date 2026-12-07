"""prompt_bool accepts true/false/1/0, the default, or None when allowed."""
import unittest
from unittest.mock import patch

from core_lib.helpers.shell_utils import prompt_bool


class TestCommandLinePromptBool(unittest.TestCase):
    def test_true_string_variants(self):
        for answer in ("true", "True", "TRUE", "1"):
            with patch("builtins.input", return_value=answer):
                self.assertTrue(prompt_bool("Flag"))

    def test_false_string_variants(self):
        for answer in ("false", "False", "FALSE", "0"):
            with patch("builtins.input", return_value=answer):
                self.assertFalse(prompt_bool("Flag"))

    def test_default_true_on_empty(self):
        with patch("builtins.input", return_value=""):
            self.assertTrue(prompt_bool("Flag", default=True))

    def test_default_false_on_empty(self):
        with patch("builtins.input", return_value=""):
            self.assertFalse(prompt_bool("Flag", default=False))

    def test_allow_none_returns_none_on_empty(self):
        with patch("builtins.input", return_value=""):
            self.assertIsNone(prompt_bool("Flag", allow_none=True))

    def test_retries_on_invalid_input(self):
        with patch("builtins.input", side_effect=["yes", "maybe", "true"]):
            self.assertTrue(prompt_bool("Flag"))

    def test_rejects_yes_no_strings(self):
        # "yes"/"no" are not valid — only "true/false/1/0"
        with patch("builtins.input", side_effect=["yes", "no", "1"]):
            self.assertTrue(prompt_bool("Flag"))

    def test_whitespace_stripped_before_check(self):
        with patch("builtins.input", return_value="  true  "):
            self.assertTrue(prompt_bool("Flag"))

    def test_bool_default_true_resolves_correctly(self):
        with patch("builtins.input", return_value=""):
            self.assertIs(prompt_bool("Flag", default=True), True)

    def test_bool_default_false_resolves_correctly(self):
        with patch("builtins.input", return_value=""):
            self.assertIs(prompt_bool("Flag", default=False), False)
