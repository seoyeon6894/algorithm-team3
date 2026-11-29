import contextlib
import hashlib
import io
from pathlib import Path
import tempfile
import unittest

from large_n_experiment import generate_corpus, parse_args, scaling_rows


class LargeNExperimentTests(unittest.TestCase):
    def test_reproducible_exact_length_and_density(self):
        with tempfile.TemporaryDirectory() as folder:
            a, b = Path(folder) / "a.txt", Path(folder) / "b.txt"
            digest = generate_corpus(a, 10_000, "알고리즘", 1_000, 42)
            self.assertEqual(digest, generate_corpus(b, 10_000, "알고리즘", 1_000, 42))
            self.assertEqual(a.read_bytes(), b.read_bytes())
            self.assertEqual(digest, hashlib.sha256(a.read_bytes()).hexdigest())
            text = a.read_text(encoding="utf-8")
            self.assertEqual(len(text), 10_000)
            for n in [1_000, 2_000, 4_000, 8_000, 10_000]:
                self.assertEqual(text[:n].count("알고리즘"), n // 1_000)
            self.assertNotEqual(text[:1_000], text[1_000:2_000])

    def test_partial_block_and_existing_file(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "input.txt"
            generate_corpus(path, 1_237, "자료", 100, 7)
            text = path.read_text(encoding="utf-8")
            self.assertEqual(len(text), 1_237)
            self.assertEqual(text.count("자료"), 12)
            with self.assertRaises(FileExistsError):
                generate_corpus(path, 100, "자료", 100, 7)
            self.assertEqual(text, path.read_text(encoding="utf-8"))

    def test_scaling_uses_actual_n_ratio(self):
        rows = []
        for n in [100, 200, 350]:
            for name, factor in [("Brute Force", 2), ("KMP", 1)]:
                rows.append({"알고리즘": name, "텍스트길이": n,
                             "시간_중앙값(ms)": n * factor, "비교횟수": n,
                             "등장횟수": 1})
        result = scaling_rows(rows)
        last = next(r for r in result if r["알고리즘"] == "KMP" and r["텍스트길이"] == 350)
        self.assertEqual(last["n증가배수"], 1.75)
        self.assertEqual(last["시간증가배수"], 1.75)
        self.assertEqual(last["인접구간_시간지수"], 1)
        self.assertEqual(last["시간순위"], 1)
        self.assertEqual(last["BF대비_속도배수"], 2)

    def test_invalid_parameters(self):
        cases = [["--size", "0"], ["--repeats", "0"], ["--min-size", "0"],
                 ["--size", "100"], ["--keyword", ""], ["--keyword", "두 단어"],
                 ["--block-size", "4"]]
        for argv in cases:
            with self.subTest(argv=argv), contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as error:
                    parse_args(argv)
                self.assertEqual(error.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
