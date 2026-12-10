"""prompt_multi_select toggles checkboxes by index until Enter applies or q cancels."""
import unittest
from unittest.mock import patch

from core_lib.helpers.shell_utils import prompt_multi_select


class TestCommandLinePromptMultiSelect(unittest.TestCase):
    def test_empty_input_applies_initial_state_unchanged(self):
        with patch("builtins.input", return_value=""), patch("builtins.print"):
            result = prompt_multi_select(
                ["a", "b", "c"], "Pick", initial_selected=[True, False, True],
            )
        self.assertEqual(result, [True, False, True])

    def test_default_initial_selected_is_all_false(self):
        with patch("builtins.input", return_value=""), patch("builtins.print"):
            result = prompt_multi_select(["a", "b", "c"], "Pick")
        self.assertEqual(result, [False, False, False])

    def test_quit_returns_none(self):
        with patch("builtins.input", return_value="q"), patch("builtins.print"):
            self.assertIsNone(prompt_multi_select(["a", "b"], "Pick"))

    def test_quit_uppercase_returns_none(self):
        with patch("builtins.input", return_value="Q"), patch("builtins.print"):
            self.assertIsNone(prompt_multi_select(["a", "b"], "Pick"))

    def test_quit_word_returns_none(self):
        for word in ("quit", "exit", "QUIT", "Exit"):
            with patch("builtins.input", return_value=word), patch("builtins.print"):
                self.assertIsNone(prompt_multi_select(["a"], "Pick"))

    def test_quit_does_not_apply_pending_toggles(self):
        # toggle then quit — toggles must be discarded
        with patch("builtins.input", side_effect=["1", "q"]), patch("builtins.print"):
            result = prompt_multi_select(
                ["a", "b"], "Pick", initial_selected=[False, False],
            )
        self.assertIsNone(result)

    def test_single_toggle_then_apply(self):
        with patch("builtins.input", side_effect=["2", ""]), patch("builtins.print"):
            result = prompt_multi_select(
                ["a", "b", "c"], "Pick", initial_selected=[False, False, False],
            )
        self.assertEqual(result, [False, True, False])

    def test_toggle_off(self):
        with patch("builtins.input", side_effect=["2", ""]), patch("builtins.print"):
            result = prompt_multi_select(
                ["a", "b", "c"], "Pick", initial_selected=[True, True, True],
            )
        self.assertEqual(result, [True, False, True])

    def test_multiple_toggles_in_single_input(self):
        with patch("builtins.input", side_effect=["1,3", ""]), patch("builtins.print"):
            result = prompt_multi_select(
                ["a", "b", "c"], "Pick", initial_selected=[False, False, False],
            )
        self.assertEqual(result, [True, False, True])

    def test_range_toggle(self):
        with patch("builtins.input", side_effect=["1-3", ""]), patch("builtins.print"):
            result = prompt_multi_select(
                ["a", "b", "c"], "Pick", initial_selected=[False, False, False],
            )
        self.assertEqual(result, [True, True, True])

    def test_multi_step_toggling(self):
        # toggle 1, then toggle 2, then apply
        with patch("builtins.input", side_effect=["1", "2", ""]), patch("builtins.print"):
            result = prompt_multi_select(
                ["a", "b", "c"], "Pick", initial_selected=[False, False, False],
            )
        self.assertEqual(result, [True, True, False])

    def test_toggle_same_index_twice_in_one_input_cancels(self):
        with patch("builtins.input", side_effect=["1,1", ""]), patch("builtins.print"):
            result = prompt_multi_select(
                ["a", "b"], "Pick", initial_selected=[False, False],
            )
        self.assertEqual(result, [False, False])

    def test_toggle_same_index_twice_across_inputs_cancels(self):
        with patch("builtins.input", side_effect=["1", "1", ""]), patch("builtins.print"):
            result = prompt_multi_select(
                ["a", "b"], "Pick", initial_selected=[False, False],
            )
        self.assertEqual(result, [False, False])

    def test_out_of_range_silently_ignored_does_not_apply(self):
        # input is non-empty (so not "apply"), but every token is invalid →
        # nothing toggles, picker keeps prompting
        with patch("builtins.input", side_effect=["99", ""]), patch("builtins.print"):
            result = prompt_multi_select(
                ["a", "b"], "Pick", initial_selected=[True, False],
            )
        self.assertEqual(result, [True, False])

    def test_non_numeric_input_keeps_prompting(self):
        with patch("builtins.input", side_effect=["abc", "1", ""]), patch("builtins.print"):
            result = prompt_multi_select(
                ["a", "b"], "Pick", initial_selected=[False, False],
            )
        self.assertEqual(result, [True, False])

    def test_whitespace_only_treated_as_empty_apply(self):
        # _prompt strips, so "   " → "" → apply
        with patch("builtins.input", return_value="   "), patch("builtins.print"):
            result = prompt_multi_select(
                ["a"], "Pick", initial_selected=[True],
            )
        self.assertEqual(result, [True])

    def test_empty_items_apply_returns_empty_list(self):
        with patch("builtins.input", return_value=""), patch("builtins.print"):
            result = prompt_multi_select([], "Pick")
        self.assertEqual(result, [])

    def test_empty_items_quit_returns_none(self):
        with patch("builtins.input", return_value="q"), patch("builtins.print"):
            self.assertIsNone(prompt_multi_select([], "Pick"))

    def test_initial_selected_length_mismatch_raises(self):
        with self.assertRaises(ValueError):
            prompt_multi_select(["a", "b"], "Pick", initial_selected=[True])

    def test_initial_selected_too_long_raises(self):
        with self.assertRaises(ValueError):
            prompt_multi_select(["a"], "Pick", initial_selected=[True, False])

    def test_initial_selected_truthiness_normalised_to_bool(self):
        # passing 1/0 should still produce a clean list[bool]
        with patch("builtins.input", return_value=""), patch("builtins.print"):
            result = prompt_multi_select(
                ["a", "b"], "Pick", initial_selected=[1, 0],
            )
        self.assertEqual(result, [True, False])
        self.assertTrue(all(isinstance(s, bool) for s in result))

    def test_label_for_called_with_each_item(self):
        seen = []
        def label(item):
            seen.append(item)
            return f'<{item}>'
        with patch("builtins.input", return_value=""), patch("builtins.print"):
            prompt_multi_select(["a", "b", "c"], "Pick", label_for=label)
        self.assertEqual(seen, ["a", "b", "c"])

    def test_label_for_default_uses_str(self):
        # arbitrary objects should render via str() with no callback
        class Obj(object):
            def __str__(self):
                return "rendered"
        with patch("builtins.input", return_value=""), patch("builtins.print") as mock_print:
            prompt_multi_select([Obj()], "Pick")
        printed = ' '.join(str(c.args[0]) for c in mock_print.call_args_list if c.args)
        self.assertIn("rendered", printed)

    def test_label_for_receives_original_item_identity(self):
        # label_for must get the *same* object the caller passed, so
        # the consumer can compute custom suffixes from item state
        sentinel = object()
        received = []
        with patch("builtins.input", return_value=""), patch("builtins.print"):
            prompt_multi_select(
                [sentinel], "Pick", label_for=lambda i: received.append(i) or "x",
            )
        self.assertIs(received[0], sentinel)

    def test_items_accepts_any_sequence(self):
        # tuple input shouldn't break — function should list() it internally
        with patch("builtins.input", side_effect=["1", ""]), patch("builtins.print"):
            result = prompt_multi_select(("a", "b"), "Pick")
        self.assertEqual(result, [True, False])

    def test_caller_iterable_not_mutated(self):
        original = ["a", "b", "c"]
        with patch("builtins.input", side_effect=["1,2,3", ""]), patch("builtins.print"):
            prompt_multi_select(original, "Pick", initial_selected=[False] * 3)
        self.assertEqual(original, ["a", "b", "c"])

    def test_initial_selected_iterable_not_mutated(self):
        initial = [False, False, False]
        with patch("builtins.input", side_effect=["1,3", ""]), patch("builtins.print"):
            prompt_multi_select(["a", "b", "c"], "Pick", initial_selected=initial)
        self.assertEqual(initial, [False, False, False])

    def test_render_shows_checkbox_marks(self):
        # both [x] and [ ] should appear when state is mixed
        with patch("builtins.input", return_value=""), patch("builtins.print") as mock_print:
            prompt_multi_select(
                ["a", "b"], "Pick", initial_selected=[True, False],
            )
        printed = '\n'.join(str(c.args[0]) for c in mock_print.call_args_list if c.args)
        self.assertIn("[x]", printed)
        self.assertIn("[ ]", printed)

    def test_render_shows_indices_one_based(self):
        with patch("builtins.input", return_value=""), patch("builtins.print") as mock_print:
            prompt_multi_select(["a", "b", "c"], "Pick")
        printed = '\n'.join(str(c.args[0]) for c in mock_print.call_args_list if c.args)
        # 1-based numbering — must show "1." not "0."
        self.assertIn("1.", printed)
        self.assertIn("3.", printed)
        self.assertNotIn("0.", printed)

    def test_render_shows_empty_message_when_no_items(self):
        with patch("builtins.input", return_value=""), patch("builtins.print") as mock_print:
            prompt_multi_select(
                [], "Pick", empty_message="<NOTHING HERE>",
            )
        printed = '\n'.join(str(c.args[0]) for c in mock_print.call_args_list if c.args)
        self.assertIn("<NOTHING HERE>", printed)

    def test_render_shows_title_each_iteration(self):
        # operator must see the updated table after every toggle round
        # (not just on the first render) — that's the whole point of looping
        title = "PICKER_TITLE_MARKER"
        with patch("builtins.input", side_effect=["1", "2", ""]), patch("builtins.print") as mock_print:
            prompt_multi_select(["a", "b"], title)
        printed_lines = [str(c.args[0]) for c in mock_print.call_args_list if c.args]
        title_renders = sum(1 for line in printed_lines if line == title)
        # 3 input rounds = 3 renders of the title
        self.assertEqual(title_renders, 3)

    def test_full_diff_workflow_matches_consumer_pattern(self):
        # mirrors the REP approval-list use case: caller passes initial
        # state, picker returns final state, caller diffs to compute
        # add/remove operations
        items = ["repo-a", "repo-b", "repo-c", "repo-d"]
        initial = [True, False, True, False]
        # operator: revoke repo-a (toggle 1), approve repo-d (toggle 4)
        with patch("builtins.input", side_effect=["1,4", ""]), patch("builtins.print"):
            final = prompt_multi_select(items, "Pick", initial_selected=initial)
        self.assertEqual(final, [False, False, True, True])
        adds = [i for i, (was, now) in enumerate(zip(initial, final)) if now and not was]
        removes = [i for i, (was, now) in enumerate(zip(initial, final)) if was and not now]
        self.assertEqual(adds, [3])
        self.assertEqual(removes, [0])
