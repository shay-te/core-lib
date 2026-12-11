"""prompt_options prints a numbered menu and returns the option picked."""
import unittest
from unittest.mock import patch

from core_lib.helpers.shell_utils import prompt_options
from tests.test_data.demo_enum import DemoEnum


class TestCommandLinePromptOptions(unittest.TestCase):
    def test_valid_selection(self):
        with patch("builtins.input", return_value="2"), patch("builtins.print"):
            self.assertEqual(prompt_options("Pick", ["a", "b", "c"]), "b")

    def test_first_and_last(self):
        with patch("builtins.input", return_value="1"), patch("builtins.print"):
            self.assertEqual(prompt_options("Pick", ["x", "y", "z"]), "x")
        with patch("builtins.input", return_value="3"), patch("builtins.print"):
            self.assertEqual(prompt_options("Pick", ["x", "y", "z"]), "z")

    def test_default_on_empty(self):
        with patch("builtins.input", return_value=""), patch("builtins.print"):
            self.assertEqual(prompt_options("Pick", ["a", "b"], default="a"), "a")

    def test_retries_on_out_of_range(self):
        with patch("builtins.input", side_effect=["0", "99", "1"]), patch("builtins.print"):
            self.assertEqual(prompt_options("Pick", ["a", "b"]), "a")

    def test_retries_on_non_numeric(self):
        with patch("builtins.input", side_effect=["abc", "2"]), patch("builtins.print"):
            self.assertEqual(prompt_options("Pick", ["a", "b"]), "b")

    def test_works_with_enum_values(self):
        with patch("builtins.input", return_value="1"), patch("builtins.print"):
            self.assertEqual(prompt_options("Pick", list(DemoEnum)), DemoEnum.first)

    def test_raises_on_empty_options(self):
        with self.assertRaises(ValueError):
            prompt_options("Pick", [])

    def test_raises_when_default_not_in_options(self):
        with self.assertRaises(ValueError):
            prompt_options("Pick", ["a", "b"], default="z")

    def test_negative_index_rejected(self):
        with patch("builtins.input", side_effect=["-1", "1"]), patch("builtins.print"):
            self.assertEqual(prompt_options("Pick", ["a", "b"]), "a")

    def test_zero_index_rejected(self):
        # list is 1-based
        with patch("builtins.input", side_effect=["0", "1"]), patch("builtins.print"):
            self.assertEqual(prompt_options("Pick", ["a", "b"]), "a")
