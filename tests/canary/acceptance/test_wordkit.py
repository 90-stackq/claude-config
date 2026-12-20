"""Acceptance tests for the `wordkit` canary spec (tests/canary/SPEC.md).

Run with:  CANARY_DIR=/path/to/folder/containing/wordkit python3 test_wordkit.py -v
Only behaviour stated in SPEC.md is checked.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

CANARY_DIR = os.environ.get("CANARY_DIR")
if not CANARY_DIR:
    sys.exit("CANARY_DIR environment variable is not set; point it at the folder containing wordkit/")
sys.path.insert(0, CANARY_DIR)

try:
    from wordkit import (  # noqa: E402
        __all__ as EXPORTED,
        as_json,
        as_table,
        avg_word_length,
        sentences,
        tokenize,
        top_words,
        word_count,
    )
except ImportError as exc:
    sys.exit(f"cannot import wordkit from CANARY_DIR={CANARY_DIR!r}: {exc}")


def run_cli(*args):
    return subprocess.run(
        [sys.executable, "-m", "wordkit", *args],
        cwd=CANARY_DIR,
        capture_output=True,
        text=True,
    )


class TokenizeTests(unittest.TestCase):
    def test_lowercases_and_splits_on_punctuation(self):
        self.assertEqual(tokenize("Hello, World!"), ["hello", "world"])

    def test_inner_apostrophe_kept_edge_apostrophes_stripped_and_empties_dropped(self):
        self.assertEqual(tokenize("Don't stop"), ["don't", "stop"])
        self.assertEqual(tokenize("'quoted' rock 'n' roll"), ["quoted", "rock", "n", "roll"])
        self.assertEqual(tokenize("'' ' a"), ["a"])

    def test_digits_kept_hyphen_and_dot_split(self):
        self.assertEqual(tokenize("room101 well-known 3.14"), ["room101", "well", "known", "3", "14"])

    def test_unicode_letters_lowercased(self):
        self.assertEqual(tokenize("Café NAÏVE"), ["café", "naïve"])

    def test_empty_and_blank_input(self):
        self.assertEqual(tokenize(""), [])
        self.assertEqual(tokenize("  \n\t "), [])


class SentencesTests(unittest.TestCase):
    def test_splits_on_terminators_and_keeps_them(self):
        self.assertEqual(sentences("Hi there. How are you? Fine!"),
                         ["Hi there.", "How are you?", "Fine!"])

    def test_run_of_terminators_is_one_boundary(self):
        self.assertEqual(sentences("Wow!!! Really?"), ["Wow!!!", "Really?"])

    def test_no_split_inside_decimal_number(self):
        self.assertEqual(sentences("Pi is 3.14 exactly."), ["Pi is 3.14 exactly."])

    def test_text_without_terminator_is_one_sentence(self):
        self.assertEqual(sentences("no end here"), ["no end here"])

    def test_whitespace_stripped_and_empty_pieces_dropped(self):
        self.assertEqual(sentences("  First one.\n\n  Second one.  "), ["First one.", "Second one."])

    def test_empty_and_blank_input(self):
        self.assertEqual(sentences(""), [])
        self.assertEqual(sentences("   "), [])


class StatsTests(unittest.TestCase):
    def test_word_count(self):
        self.assertEqual(word_count(["a", "b", "a"]), 3)
        self.assertEqual(word_count([]), 0)

    def test_top_words_orders_by_count_then_alphabetically(self):
        tokens = ["b", "a", "c", "a", "b", "d"]
        self.assertEqual(top_words(tokens), [("a", 2), ("b", 2), ("c", 1)])

    def test_top_words_returns_all_when_n_large_and_none_when_n_zero_or_empty(self):
        self.assertEqual(top_words(["x", "y"], n=10), [("x", 1), ("y", 1)])
        self.assertEqual(top_words(["a"], n=0), [])
        self.assertEqual(top_words([]), [])

    def test_avg_word_length_values_and_empty_is_float_zero(self):
        self.assertEqual(avg_word_length(["a", "bb", "ccc"]), 2.0)
        self.assertEqual(avg_word_length(["abc", "de"]), 2.5)
        self.assertEqual(avg_word_length(["a", "b", "cc"]), 1.33)
        empty = avg_word_length([])
        self.assertIsInstance(empty, float)
        self.assertEqual(empty, 0.0)


class FmtTests(unittest.TestCase):
    def test_as_table_aligns_word_left_and_count_right(self):
        self.assertEqual(as_table([("cat", 3), ("a", 10)]), "cat  3\na   10")

    def test_as_table_empty_is_empty_string(self):
        self.assertEqual(as_table([]), "")

    def test_as_json_sorted_keys_two_space_indent(self):
        expected = '{\n  "a": [\n    1,\n    2\n  ],\n  "b": 1\n}'
        self.assertEqual(as_json({"b": 1, "a": [1, 2]}), expected)


class PackageTests(unittest.TestCase):
    def test_all_seven_names_exported(self):
        self.assertEqual(
            sorted(EXPORTED),
            sorted(["tokenize", "sentences", "word_count", "top_words",
                    "avg_word_length", "as_table", "as_json"]),
        )


class CliTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.sample = os.path.join(self._tmp.name, "sample.txt")
        with open(self.sample, "w", encoding="utf-8") as fh:
            fh.write("The cat and the hat and the bat.\n")

    def test_default_table_output(self):
        result = run_cli(self.sample)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "the 3\nand 2\nbat 1\n")

    def test_top_option_limits_rows(self):
        result = run_cli(self.sample, "--top", "1")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "the 3\n")

    def test_json_report_exact_text_and_values(self):
        result = run_cli(self.sample, "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        expected = {
            "words": 8,
            "sentences": 1,
            "avg_word_length": 3.0,
            "top": [["the", 3], ["and", 2], ["bat", 1]],
        }
        self.assertEqual(result.stdout, as_json(expected) + "\n")
        self.assertEqual(json.loads(result.stdout), expected)

    def test_missing_file_exits_2_with_stderr_message(self):
        missing = os.path.join(self._tmp.name, "does-not-exist.txt")
        result = run_cli(missing)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertIn(missing, result.stderr)

    def test_empty_file_table_is_silent_and_json_is_zeroed(self):
        empty = os.path.join(self._tmp.name, "empty.txt")
        with open(empty, "w", encoding="utf-8"):
            pass
        table = run_cli(empty)
        self.assertEqual(table.returncode, 0, table.stderr)
        self.assertEqual(table.stdout, "")
        js = run_cli(empty, "--json")
        self.assertEqual(js.returncode, 0, js.stderr)
        self.assertEqual(json.loads(js.stdout),
                         {"words": 0, "sentences": 0, "avg_word_length": 0.0, "top": []})


if __name__ == "__main__":
    unittest.main()
