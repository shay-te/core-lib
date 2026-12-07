"""prompt_comma_list parses a comma-separated answer, with default and empty rules."""
import unittest
from unittest.mock import patch

from core_lib.helpers.shell_utils import prompt_comma_list


class TestCommandLinePromptCommaList(unittest.TestCase):
    def test_basic_parsing(self):
        with patch("builtins.input", return_value="a, b, c"):
            self.assertEqual(prompt_comma_list("Values"), ["a", "b", "c"])

    def test_returns_empty_list_on_empty_input(self):
        with patch("builtins.input", return_value=""):
            self.assertEqual(prompt_comma_list("Values"), [])

    def test_returns_default_on_empty_input(self):
        with patch("builtins.input", return_value=""):
            self.assertEqual(prompt_comma_list("Values", default=["x", "y"]), ["x", "y"])

    def test_default_is_not_mutated(self):
        default = ["x"]
        with patch("builtins.input", return_value=""):
            result = prompt_comma_list("Values", default=default)
        result.append("mutated")
        self.assertEqual(default, ["x"])

    def test_ignores_empty_segments(self):
        with patch("builtins.input", return_value="a,,b, ,c"):
            self.assertEqual(prompt_comma_list("Values"), ["a", "b", "c"])

    def test_with_int_parser(self):
        with patch("builtins.input", return_value="1, 3 ,4,5, ,10"):
            self.assertEqual(prompt_comma_list("Values", value_parser=int), [1, 3, 4, 5, 10])

    def test_retries_when_parser_raises(self):
        with patch("builtins.input", side_effect=["not,valid,ints", "1,2,3"]):
            self.assertEqual(prompt_comma_list("Values", value_parser=int), [1, 2, 3])

    def test_allow_empty_false_retries_on_empty_result(self):
        with patch("builtins.input", side_effect=["", "a,b"]):
            self.assertEqual(prompt_comma_list("Values", allow_empty=False), ["a", "b"])

    def test_only_commas_returns_empty(self):
        with patch("builtins.input", return_value=",,,"):
            self.assertEqual(prompt_comma_list("Values"), [])

    def test_single_item_no_comma(self):
        with patch("builtins.input", return_value="hello"):
            self.assertEqual(prompt_comma_list("Values"), ["hello"])

    def test_parser_error_retries_entire_input(self):
        # "1,two,3" — "two" makes int() raise, entire input retried
        with patch("builtins.input", side_effect=["1,two,3", "1,2,3"]):
            self.assertEqual(prompt_comma_list("Values", value_parser=int), [1, 2, 3])

    def test_default_is_returned_as_copy_not_reference(self):
        original = ["x", "y"]
        with patch("builtins.input", return_value=""):
            result = prompt_comma_list("Values", default=original)
        result.append("z")
        self.assertEqual(original, ["x", "y"])  # original unmodified

    def test_whitespace_only_input_treated_as_empty(self):
        with patch("builtins.input", side_effect=["   ", "a,b"]):
            self.assertEqual(prompt_comma_list("Values", allow_empty=False), ["a", "b"])
