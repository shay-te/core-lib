"""prompt_file_name keeps only letters and underscores, turning hyphens into underscores."""
import unittest
from unittest.mock import patch

from core_lib.helpers import shell_utils


class TestCommandLinePromptFileName(unittest.TestCase):
    def test_hyphens_become_underscores(self):
        with patch("builtins.input", return_value="my-file"):
            self.assertEqual(shell_utils.prompt_file_name("Name"), "my_file")

    def test_unsafe_characters_removed(self):
        with patch("builtins.input", return_value="my file1.txt"):
            self.assertEqual(shell_utils.prompt_file_name("Name"), "myfiletxt")

    def test_retries_until_something_safe_remains(self):
        with patch("builtins.input", side_effect=["123", "", "ok"]) as mock_input:
            self.assertEqual(shell_utils.prompt_file_name("Name"), "ok")
        self.assertEqual(mock_input.call_count, 3)

    def test_prompt_text(self):
        with patch("builtins.input", return_value="ok") as mock_input:
            shell_utils.prompt_file_name("Name")
        mock_input.assert_called_once_with("Name: ")
