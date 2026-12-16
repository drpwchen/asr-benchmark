"""Hand-computable checks for eval_cer.py.  Run:  python -m unittest discover -s tests -v
(needs jiwer and opencc-python-reimplemented)."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import eval_cer as E  # noqa: E402


class Normalize(unittest.TestCase):
    def test_punctuation_and_spaces_vanish(self):
        self.assertEqual(E.normalize("你好，世界！ 今天 · 好"), "你好世界今天好")

    def test_latin_lowercased_digits_kept(self):
        self.assertEqual(E.normalize("Hello, World 2024"), "helloworld2024")

    def test_traditional_becomes_simplified(self):
        self.assertEqual(E.normalize("語音識別"), "语音识别")


class Errors(unittest.TestCase):
    def test_one_substitution(self):
        # 今天天气好 -> 今天天汽好 : 1 substitution over 5 reference chars
        r = E.score_pair("今天天气好", "今天天汽好")
        self.assertEqual((r["S"], r["D"], r["I"], r["ref_chars"]), (1, 0, 0, 5))

    def test_one_deletion(self):
        # 今天天气好 -> 今天气好 : the second 天 is missing
        r = E.score_pair("今天天气好", "今天气好")
        self.assertEqual((r["S"], r["D"], r["I"], r["ref_chars"]), (0, 1, 0, 5))

    def test_one_insertion(self):
        # 今天天气 -> 今天天天气 : one extra 天 over 4 reference chars
        r = E.score_pair("今天天气", "今天天天气")
        self.assertEqual((r["S"], r["D"], r["I"], r["ref_chars"]), (0, 0, 1, 4))

    def test_script_and_punctuation_do_not_count(self):
        r = E.score_pair("语音识别，很准。", "語音識別 很準")
        self.assertEqual(r["errors"], 0)

    def test_empty_hypothesis_is_all_deletions(self):
        r = E.score_pair("你好吗", "")
        self.assertEqual((r["S"], r["D"], r["I"], r["ref_chars"]), (0, 3, 0, 3))

    def test_english_case_and_spacing_ignored(self):
        self.assertEqual(E.score_pair("Join Capture 而已", "join capture而已")["errors"], 0)


class Aggregation(unittest.TestCase):
    def test_micro_average_differs_from_mean(self):
        # s1: 4 ref chars, 0 errors.  s2: 1 ref char, 1 error.
        # overall = 1/5 = 0.2 ; mean of sentences = (0 + 1)/2 = 0.5 ; median = 0.5
        out = E.score_pairs([("a", "今天天气", "今天天气"), ("b", "好", "坏")])
        self.assertEqual((out["errors"], out["ref_chars"]), (1, 5))
        self.assertAlmostEqual(out["cer"], 0.2)
        self.assertAlmostEqual(out["mean_sentence_cer"], 0.5)
        self.assertAlmostEqual(out["median_sentence_cer"], 0.5)

    def test_head_to_head(self):
        a = E.score_pairs([("1", "你好", "你好"), ("2", "再见", "再贱"), ("3", "谢谢", "谢谢")])["rows"]
        b = E.score_pairs([("1", "你好", "你号"), ("2", "再见", "再贱"), ("3", "谢谢", "谢")])["rows"]
        self.assertEqual(E.head_to_head(a, b), (2, 0, 1))
        self.assertEqual(E.head_to_head(b, a), (0, 2, 1))

    def test_head_to_head_rejects_mismatched_ids(self):
        a = E.score_pairs([("1", "你好", "你好")])["rows"]
        b = E.score_pairs([("2", "你好", "你好")])["rows"]
        with self.assertRaises(ValueError):
            E.head_to_head(a, b)


class Cli(unittest.TestCase):
    def test_cli_reads_tsv_and_prints_cer(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "sys.tsv")
            with open(p, "w", encoding="utf-8") as f:
                f.write("a\t今天天气好\t今天天汽好\nb\t再见\t\n")
            import io
            from contextlib import redirect_stdout
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(E.main([p]), 0)
            # 1 sub + 2 deletions = 3 errors over 7 chars = 42.86%
            self.assertIn("42.86%", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
