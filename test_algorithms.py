import random
import unittest
from algorithms import ALGORITHMS
from ranking import merge_sort_results, priority_score
from experiments import compare_all


class AlgorithmTests(unittest.TestCase):
    def test_examples(self):
        examples = [
            ("aaaaa", "aa"), ("ababa", "aba"), ("abc", ""),
            ("ABC DEF 가나다 가나다", "가나다"), ("a", "abc"),
            ("abcabcabc", "abc"), ("abc", "z"),
            ("abababab", "bab"), ("aaaaaaab", "aab")
        ]
        for text, pattern in examples:
            self.check(text, pattern)

    def test_random(self):
        random.seed(19)
        alphabet = "ab가나Z"
        for _ in range(2500):
            n, m = random.randint(0, 80), random.randint(0, 15)
            text = "".join(random.choices(alphabet, k=n))
            pattern = "".join(random.choices(alphabet, k=m))
            self.check(text, pattern)

    def check(self, text, pattern):
        expected = [] if not pattern else [i for i in range(len(text)-len(pattern)+1) if text[i:i+len(pattern)] == pattern]
        for name, fn in ALGORITHMS.items():
            with self.subTest(name=name, text=text, pattern=pattern):
                got, comparisons = fn(text, pattern)
                self.assertEqual(got, expected)
                self.assertGreaterEqual(comparisons, 0)

    def test_merge(self):
        vals = [{"score": 3, "id": "a"}, {"score": 8, "id": "b"}, {"score": 3, "id": "c"}]
        self.assertEqual([v["id"] for v in merge_sort_results(vals)], ["b", "a", "c"])

    def test_compare(self):
        docs = [{"id":"1", "filename":"자료구조.pdf", "pages":[{"page":1,"text":"가가나다가나"}], "subject":"알고리즘"}]
        rows, consistent = compare_all(docs, "가나", repeats=2)
        self.assertTrue(consistent)
        self.assertEqual(len(rows), 4)


if __name__ == "__main__":
    unittest.main()
