"""prompt_enum lists the enum and returns the integer value picked."""
import unittest
from unittest.mock import patch

from core_lib.helpers.shell_utils import prompt_enum
from tests.test_data.demo_enum import DemoEnum


class TestCommandLinePromptEnum(unittest.TestCase):
    def test_valid_selection(self):
        with patch("builtins.input", return_value="1"), patch("builtins.print"):
            self.assertEqual(prompt_enum(DemoEnum, "Pick"), 1)

    def test_all_valid_values(self):
        for val in (1, 2, 3):
            with patch("builtins.input", return_value=str(val)), patch("builtins.print"):
                self.assertEqual(prompt_enum(DemoEnum, "Pick"), val)

    def test_default_on_empty(self):
        with patch("builtins.input", return_value=""), patch("builtins.print"):
            self.assertEqual(prompt_enum(DemoEnum, "Pick", default=2), 2)

    def test_retries_on_invalid_number(self):
        with patch("builtins.input", side_effect=["99", "0", "2"]), patch("builtins.print"):
            self.assertEqual(prompt_enum(DemoEnum, "Pick"), 2)

    def test_retries_on_non_numeric(self):
        with patch("builtins.input", side_effect=["abc", "3"]), patch("builtins.print"):
            self.assertEqual(prompt_enum(DemoEnum, "Pick"), 3)

    def test_rejects_float_input(self):
        with patch("builtins.input", side_effect=["1.5", "2"]), patch("builtins.print"):
            self.assertEqual(prompt_enum(DemoEnum, "Pick"), 2)

    def test_rejects_negative_value(self):
        with patch("builtins.input", side_effect=["-1", "1"]), patch("builtins.print"):
            self.assertEqual(prompt_enum(DemoEnum, "Pick"), 1)
