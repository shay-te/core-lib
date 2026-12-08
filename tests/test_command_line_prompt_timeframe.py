"""prompt_timeframe accepts a duration, boot/startup as 0s, the default, or empty when allowed."""
import unittest
from unittest.mock import patch

from core_lib.helpers import shell_utils


class TestCommandLinePromptTimeframe(unittest.TestCase):
    def test_duration_returned_as_typed(self):
        with patch("builtins.input", return_value="1h30m"):
            self.assertEqual(shell_utils.prompt_timeframe("Delay"), "1h30m")

    def test_boot_means_zero_seconds(self):
        with patch("builtins.input", return_value="boot"):
            self.assertEqual(shell_utils.prompt_timeframe("Delay"), "0s")

    def test_startup_means_zero_seconds(self):
        with patch("builtins.input", return_value="startup"):
            self.assertEqual(shell_utils.prompt_timeframe("Delay"), "0s")

    def test_retries_on_unparseable(self):
        with patch("builtins.input", side_effect=["soon", "5s"]) as mock_input:
            self.assertEqual(shell_utils.prompt_timeframe("Delay"), "5s")
        self.assertEqual(mock_input.call_count, 2)

    def test_empty_uses_default(self):
        with patch("builtins.input", return_value=""):
            self.assertEqual(shell_utils.prompt_timeframe("Delay", default="10m"), "10m")

    def test_empty_default_boot_means_zero_seconds(self):
        with patch("builtins.input", return_value=""):
            self.assertEqual(shell_utils.prompt_timeframe("Delay", default="boot"), "0s")

    def test_empty_allowed_returns_empty_string(self):
        with patch("builtins.input", return_value=""):
            self.assertEqual(shell_utils.prompt_timeframe("Delay", allow_empty=True), "")

    def test_empty_not_allowed_and_no_default_retries(self):
        with patch("builtins.input", side_effect=["", "5s"]) as mock_input:
            self.assertEqual(shell_utils.prompt_timeframe("Delay"), "5s")
        self.assertEqual(mock_input.call_count, 2)
