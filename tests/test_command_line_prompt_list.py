"""prompt_list returns the 0-based index picked, re-asking when validation rejects it."""
import unittest
from unittest.mock import patch

from core_lib.helpers.shell_utils import prompt_list


class TestCommandLinePromptList(unittest.TestCase):
    def test_returns_zero_based_index(self):
        with patch("builtins.input", return_value="1"), patch("builtins.print"):
            self.assertEqual(prompt_list(["a", "b", "c"], "Pick"), 0)
        with patch("builtins.input", return_value="3"), patch("builtins.print"):
            self.assertEqual(prompt_list(["a", "b", "c"], "Pick"), 2)

    def test_retries_on_out_of_range(self):
        with patch("builtins.input", side_effect=["0", "99", "2"]), patch("builtins.print"):
            self.assertEqual(prompt_list(["a", "b", "c"], "Pick"), 1)

    def test_retries_on_non_numeric(self):
        with patch("builtins.input", side_effect=["abc", "1"]), patch("builtins.print"):
            self.assertEqual(prompt_list(["a", "b"], "Pick"), 0)

    def test_validate_callback_rejects_duplicate(self):
        rejected = set()
        def no_duplicates(val):
            if val in rejected:
                return False
            rejected.add(val)
            return True
        # first pick "a" (idx 0), then try "a" again (rejected), then pick "b" (idx 1)
        with patch("builtins.input", side_effect=["1", "1", "2"]), patch("builtins.print"):
            self.assertEqual(prompt_list(["a", "b"], "Pick", validate_callback=no_duplicates), 0)
            self.assertEqual(prompt_list(["a", "b"], "Pick", validate_callback=no_duplicates), 1)

    def test_default_used_on_empty(self):
        with patch("builtins.input", return_value=""), patch("builtins.print"):
            self.assertEqual(prompt_list(["a", "b", "c"], "Pick", default=2), 1)

    def test_zero_index_rejected(self):
        # 1-based, so 0 is invalid
        with patch("builtins.input", side_effect=["0", "1"]), patch("builtins.print"):
            self.assertEqual(prompt_list(["a", "b"], "Pick"), 0)

    def test_beyond_length_rejected(self):
        with patch("builtins.input", side_effect=["99", "2"]), patch("builtins.print"):
            self.assertEqual(prompt_list(["a", "b"], "Pick"), 1)

    def test_negative_index_rejected(self):
        with patch("builtins.input", side_effect=["-1", "1"]), patch("builtins.print"):
            self.assertEqual(prompt_list(["a", "b"], "Pick"), 0)

    def test_validate_callback_shows_fail_message_then_retries(self):
        reject_count = [0]
        def reject_once(val):
            reject_count[0] += 1
            return reject_count[0] > 1
        with patch("builtins.input", side_effect=["1", "1"]), patch("builtins.print"):
            self.assertEqual(prompt_list(["a", "b"], "Pick", validate_callback=reject_once), 0)

    def test_title_again_after_out_of_range_following_rejected_item(self):
        with patch("builtins.print"), patch("builtins.input", side_effect=["1", "9", "2"]) as mock_input:
            result = prompt_list(["a", "b"], "Pick", validate_callback=lambda item: item != "a", validate_fail_message="Taken")
        self.assertEqual(result, 1)
        prompts = [prompt_call.args[0] for prompt_call in mock_input.call_args_list]
        self.assertEqual(prompts, ["Pick: ", "Taken: ", "Pick: "])
