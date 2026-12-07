"""_parse_toggle_indices turns "1,3,5-7" into 0-based indices, dropping bad tokens."""
import unittest

from core_lib.helpers.shell_utils import _parse_toggle_indices


class TestCommandLineParseToggleIndices(unittest.TestCase):
    def test_empty_string(self):
        self.assertEqual(_parse_toggle_indices("", 5), [])

    def test_whitespace_only(self):
        self.assertEqual(_parse_toggle_indices("   ", 5), [])

    def test_single_index_one_based_to_zero_based(self):
        self.assertEqual(_parse_toggle_indices("1", 5), [0])
        self.assertEqual(_parse_toggle_indices("5", 5), [4])

    def test_comma_separated(self):
        self.assertEqual(_parse_toggle_indices("1,3,5", 5), [0, 2, 4])

    def test_space_separated(self):
        self.assertEqual(_parse_toggle_indices("1 3 5", 5), [0, 2, 4])

    def test_mixed_commas_and_spaces(self):
        self.assertEqual(_parse_toggle_indices("1, 3 5", 5), [0, 2, 4])

    def test_range_inclusive(self):
        self.assertEqual(_parse_toggle_indices("1-3", 5), [0, 1, 2])

    def test_mixed_range_and_singles(self):
        self.assertEqual(_parse_toggle_indices("1-3,7", 10), [0, 1, 2, 6])

    def test_reversed_range_normalises(self):
        # "3-1" should still yield 1..3 — order in input shouldn't matter
        self.assertEqual(_parse_toggle_indices("3-1", 5), [0, 1, 2])

    def test_single_element_range(self):
        self.assertEqual(_parse_toggle_indices("2-2", 5), [1])

    def test_out_of_range_single_dropped(self):
        self.assertEqual(_parse_toggle_indices("99", 3), [])

    def test_out_of_range_range_partially_clamped(self):
        # "1-5" with max=3 should yield 1,2,3 (not error)
        self.assertEqual(_parse_toggle_indices("1-5", 3), [0, 1, 2])

    def test_range_starting_above_max_drops(self):
        self.assertEqual(_parse_toggle_indices("8-10", 5), [])

    def test_non_numeric_token_dropped(self):
        self.assertEqual(_parse_toggle_indices("abc, 1", 5), [0])

    def test_non_numeric_in_range_dropped(self):
        self.assertEqual(_parse_toggle_indices("a-b", 5), [])
        self.assertEqual(_parse_toggle_indices("1-abc", 5), [])
        self.assertEqual(_parse_toggle_indices("abc-3", 5), [])

    def test_zero_rejected(self):
        # 1-based input — 0 is invalid
        self.assertEqual(_parse_toggle_indices("0", 5), [])

    def test_negative_single_rejected(self):
        # int("-5") parses but fails the 1<=n<=max check
        self.assertEqual(_parse_toggle_indices("-5", 5), [])

    def test_range_with_zero_clamps(self):
        # "0-2" — zero clamped out, 1 and 2 kept
        self.assertEqual(_parse_toggle_indices("0-2", 5), [0, 1])

    def test_max_index_zero_drops_everything(self):
        # empty items list — all input is invalid
        self.assertEqual(_parse_toggle_indices("1,2,3", 0), [])

    def test_duplicates_preserved(self):
        # toggle semantics rely on this — "1,1" toggles twice (no-op)
        self.assertEqual(_parse_toggle_indices("1,1", 5), [0, 0])

    def test_preserves_input_order(self):
        # order matters when the consumer applies XOR semantics
        self.assertEqual(_parse_toggle_indices("3,1,2", 5), [2, 0, 1])

    def test_garbage_around_valid_tokens(self):
        self.assertEqual(_parse_toggle_indices("1, foo, 2-3, bar", 5), [0, 1, 2])

    def test_lone_dash_dropped(self):
        # leading-dash branch shouldn't be treated as a range
        self.assertEqual(_parse_toggle_indices("-", 5), [])

    def test_trailing_dash_dropped(self):
        self.assertEqual(_parse_toggle_indices("1-", 5), [])

    def test_double_dash_token_dropped(self):
        self.assertEqual(_parse_toggle_indices("1-2-3, 4", 5), [3])
