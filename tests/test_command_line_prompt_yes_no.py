"""prompt_yes_no accepts only yes/no answers, or the default on an empty answer."""
import unittest
from unittest.mock import patch

from core_lib.helpers.shell_utils import prompt_yes_no


class TestCommandLinePromptYesNo(unittest.TestCase):
    def test_yes_variants(self):
        for answer in ("y", "Y", "yes", "YES", "Yes"):
            with patch("builtins.input", return_value=answer):
                self.assertTrue(prompt_yes_no("Continue", default=False))

    def test_no_variants(self):
        for answer in ("n", "N", "no", "NO", "No"):
            with patch("builtins.input", return_value=answer):
                self.assertFalse(prompt_yes_no("Continue", default=True))

    def test_empty_uses_true_default(self):
        with patch("builtins.input", return_value=""):
            self.assertTrue(prompt_yes_no("Continue", default=True))

    def test_empty_uses_false_default(self):
        with patch("builtins.input", return_value=""):
            self.assertFalse(prompt_yes_no("Continue", default=False))

    def test_retries_on_invalid_input(self):
        with patch("builtins.input", side_effect=["maybe", "nope", "y"]):
            self.assertTrue(prompt_yes_no("Continue"))

    def test_retries_when_no_default_and_empty(self):
        with patch("builtins.input", side_effect=["", "n"]):
            self.assertFalse(prompt_yes_no("Continue", default=None))

    def test_rejects_true_false_strings(self):
        # "true"/"false" are not valid — only "y/yes/n/no"
        with patch("builtins.input", side_effect=["true", "false", "y"]):
            self.assertTrue(prompt_yes_no("Continue"))

    def test_rejects_numeric_input(self):
        with patch("builtins.input", side_effect=["1", "0", "n"]):
            self.assertFalse(prompt_yes_no("Continue"))

    def test_whitespace_with_valid_answer(self):
        # _prompt strips — "  yes  " becomes "yes"
        with patch("builtins.input", return_value="  yes  "):
            self.assertTrue(prompt_yes_no("Continue", default=False))

    def test_partial_word_rejected(self):
        with patch("builtins.input", side_effect=["ye", "yess", "yes"]):
            self.assertTrue(prompt_yes_no("Continue"))
