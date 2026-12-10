"""prompt_email accepts only a valid email address, or the default on an empty answer."""
import unittest
from unittest.mock import patch

from core_lib.helpers import shell_utils


class TestCommandLinePromptEmail(unittest.TestCase):
    def test_valid_email_returned(self):
        with patch("builtins.input", return_value="a@b.com"):
            self.assertEqual(shell_utils.prompt_email("Email"), "a@b.com")

    def test_retries_on_invalid(self):
        with patch("builtins.input", side_effect=["bad", "x@y", "a@b.com"]) as mock_input:
            self.assertEqual(shell_utils.prompt_email("Email"), "a@b.com")
        self.assertEqual(mock_input.call_count, 3)

    def test_empty_uses_default(self):
        with patch("builtins.input", return_value="") as mock_input:
            self.assertEqual(shell_utils.prompt_email("Email", default="d@e.com"), "d@e.com")
        mock_input.assert_called_once_with("Email [default: d@e.com]: ")

    def test_typed_value_beats_default(self):
        with patch("builtins.input", return_value="a@b.com"):
            self.assertEqual(shell_utils.prompt_email("Email", default="d@e.com"), "a@b.com")

    def test_empty_without_default_retries(self):
        with patch("builtins.input", side_effect=["", "a@b.com"]) as mock_input:
            self.assertEqual(shell_utils.prompt_email("Email"), "a@b.com")
        self.assertEqual(mock_input.call_count, 2)
