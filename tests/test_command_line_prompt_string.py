"""prompt_string retries until the answer is not empty."""
import unittest
from unittest.mock import patch

from core_lib.helpers import shell_utils


class TestCommandLinePromptString(unittest.TestCase):
    def test_returns_value_immediately(self):
        with patch("builtins.input", return_value="hello"):
            self.assertEqual(shell_utils.prompt_string("Name: "), "hello")

    def test_retries_on_empty_until_non_empty(self):
        with patch("builtins.input", side_effect=["", "  ", "value"]):
            self.assertEqual(shell_utils.prompt_string("Name: "), "value")

    def test_strips_whitespace(self):
        with patch("builtins.input", return_value="  hello  "):
            self.assertEqual(shell_utils.prompt_string("Name: "), "hello")

    def test_whitespace_only_counts_as_empty(self):
        # "   ".strip() == "" — treated as empty, retries
        with patch("builtins.input", side_effect=["   ", "\t", "ok"]):
            self.assertEqual(shell_utils.prompt_string("Name: "), "ok")
