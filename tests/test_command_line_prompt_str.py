"""prompt_str applies its default, empty/none rules and validation, and shows the matching prompt."""
import unittest
from unittest.mock import patch

from core_lib.helpers.shell_utils import prompt_str


class TestCommandLinePromptStr(unittest.TestCase):
    def test_returns_typed_value(self):
        with patch("builtins.input", return_value="hello"):
            self.assertEqual(prompt_str("Name"), "hello")

    def test_returns_default_on_empty(self):
        with patch("builtins.input", return_value=""):
            self.assertEqual(prompt_str("Name", default="core-lib"), "core-lib")

    def test_retries_when_no_default_and_empty(self):
        with patch("builtins.input", side_effect=["", "", "value"]):
            self.assertEqual(prompt_str("Name"), "value")

    def test_allow_empty_returns_empty_string(self):
        with patch("builtins.input", return_value=""):
            self.assertEqual(prompt_str("Optional", allow_empty=True), "")

    def test_allow_none_returns_none_on_empty(self):
        with patch("builtins.input", return_value=""):
            self.assertIsNone(prompt_str("Optional", allow_none=True))

    def test_allow_none_takes_precedence_over_allow_empty(self):
        with patch("builtins.input", return_value=""):
            self.assertIsNone(prompt_str("Optional", allow_empty=True, allow_none=True))

    def test_validate_callback_retries_on_failure(self):
        calls = []
        def reject_first(v):
            calls.append(v)
            return len(calls) > 1
        with patch("builtins.input", side_effect=["bad", "good"]):
            self.assertEqual(prompt_str("Name", validate_callback=reject_first), "good")

    def test_validate_callback_passes_on_success(self):
        with patch("builtins.input", return_value="valid"):
            self.assertEqual(prompt_str("Name", validate_callback=lambda v: v == "valid"), "valid")

    def test_validate_callback_never_called_when_empty_uses_default(self):
        called = []
        with patch("builtins.input", return_value=""):
            result = prompt_str("Name", default="default", validate_callback=lambda v: called.append(v) or True)
        self.assertEqual(result, "default")
        self.assertEqual(called, [])

    def test_typed_value_overrides_default(self):
        with patch("builtins.input", return_value="typed"):
            self.assertEqual(prompt_str("Name", default="default"), "typed")

    def test_strips_whitespace(self):
        with patch("builtins.input", return_value="  hello  "):
            self.assertEqual(prompt_str("Name"), "hello")

    def test_whitespace_only_treated_as_empty(self):
        # "   ".strip() == "" — same as pressing enter
        with patch("builtins.input", side_effect=["   ", "real"]):
            self.assertEqual(prompt_str("Name"), "real")

    def test_validate_callback_receives_stripped_value(self):
        received = []
        with patch("builtins.input", return_value="  hello  "):
            prompt_str("Name", validate_callback=lambda v: received.append(v) or True)
        self.assertEqual(received, ["hello"])

    def test_validate_callback_called_on_each_retry(self):
        attempts = []
        def track(v):
            attempts.append(v)
            return len(attempts) >= 3  # accept on 3rd try
        with patch("builtins.input", side_effect=["a", "b", "c"]):
            result = prompt_str("Name", validate_callback=track)
        self.assertEqual(result, "c")
        self.assertEqual(attempts, ["a", "b", "c"])

    def test_validate_callback_not_called_on_empty_with_allow_none(self):
        called = []
        with patch("builtins.input", return_value=""):
            result = prompt_str("Name", allow_none=True, validate_callback=lambda v: called.append(v) or True)
        self.assertIsNone(result)
        self.assertEqual(called, [])

    def test_default_none_with_allow_empty_returns_empty_not_none(self):
        # allow_empty wins when default is None and allow_none is False
        with patch("builtins.input", return_value=""):
            self.assertEqual(prompt_str("Name", allow_empty=True), "")

    def test_fail_message_after_rejected_value_and_title_again_after_empty(self):
        with patch("builtins.input", side_effect=["bad", "", "good"]) as mock_input:
            result = prompt_str("Name", validate_callback=lambda value: value == "good", validate_fail_message="Try again")
        self.assertEqual(result, "good")
        prompts = [prompt_call.args[0] for prompt_call in mock_input.call_args_list]
        self.assertEqual(prompts, ["Name: ", "Try again: ", "Name: "])
