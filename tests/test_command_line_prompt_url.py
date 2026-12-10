"""prompt_url accepts only a valid URL, the default, or an empty answer when allowed."""
import unittest
from unittest.mock import patch

from core_lib.helpers import shell_utils


class TestCommandLinePromptUrl(unittest.TestCase):
    def test_valid_url_returned(self):
        with patch("builtins.input", return_value="https://acme.com"):
            self.assertEqual(shell_utils.prompt_url("Url"), "https://acme.com")

    def test_retries_on_invalid(self):
        with patch("builtins.input", side_effect=["acme", "ftp://acme.com", "https://acme.com"]) as mock_input:
            self.assertEqual(shell_utils.prompt_url("Url"), "https://acme.com")
        self.assertEqual(mock_input.call_count, 3)

    def test_empty_uses_default(self):
        with patch("builtins.input", return_value=""):
            self.assertEqual(shell_utils.prompt_url("Url", default="https://acme.com"), "https://acme.com")

    def test_empty_allowed_returns_empty_string(self):
        with patch("builtins.input", return_value=""):
            self.assertEqual(shell_utils.prompt_url("Url", allow_empty=True), "")

    def test_empty_not_allowed_and_no_default_retries(self):
        with patch("builtins.input", side_effect=["", "https://acme.com"]) as mock_input:
            self.assertEqual(shell_utils.prompt_url("Url"), "https://acme.com")
        self.assertEqual(mock_input.call_count, 2)

    def test_invalid_value_still_retries_when_empty_allowed(self):
        with patch("builtins.input", side_effect=["acme", ""]) as mock_input:
            self.assertEqual(shell_utils.prompt_url("Url", allow_empty=True), "")
        self.assertEqual(mock_input.call_count, 2)
