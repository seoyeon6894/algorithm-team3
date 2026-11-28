import random
import unittest
from algorithms import ALGORITHMS, choose_algorithm, pattern_period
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

    def test_random_repetitive(self):
        """good-suffix 규칙이 자주 쓰이는 반복적인 문자열 (알파벳 2~3개, 긴 패턴)."""
        random.seed(7)
        for _ in range(3000):
            alphabet = random.choice(["ab", "abc", "가나"])
            n, m = random.randint(0, 120), random.randint(1, 20)
            text = "".join(random.choices(alphabet, k=n))
            pattern = "".join(random.choices(alphabet, k=m))
            if random.random() < 0.5 and n >= m:  # 절반은 텍스트에 실제로 있는 패턴
                start = random.randint(0, n - m)
                pattern = text[start:start + m]
            self.check(text, pattern)

    def test_comparison_counting(self):
        text, pattern = "abcdefgh" * 50, "zzzz"
        n, m = len(text), len(pattern)
        # Brute Force: 모든 창에서 첫 글자부터 불일치 → 정확히 n-m+1회
        self.assertEqual(ALGORITHMS["Brute Force"](text, pattern)[1], n - m + 1)
        # Rabin-Karp: 창마다 해시 비교 1회는 반드시 센다
        self.assertGreaterEqual(ALGORITHMS["Rabin-Karp"](text, pattern)[1], n - m + 1)
        # Boyer-Moore: 패턴 문자가 텍스트에 없으면 m칸씩 건너뜀 → 대략 n/m회 (+ 전처리)
        bm = ALGORITHMS["Boyer-Moore"](text, pattern)[1]
        self.assertLess(bm, n // m + 2 * m)
        # good-suffix 표 구성 비교도 포함되는지 (전처리만으로도 비교가 생기는 패턴)
        self.assertGreater(ALGORITHMS["Boyer-Moore"]("b", "a")[1], 0)
        self.assertGreater(ALGORITHMS["Boyer-Moore"]("xyz", "aa")[1], 1)

    def test_pattern_period(self):
        cases = {"aaaa": 1, "abab": 2, "abcabc": 3, "abcab": 3, "알고리즘": 4, "a": 1, "ab": 2}
        for pattern, period in cases.items():
            with self.subTest(pattern=pattern):
                self.assertEqual(pattern_period(pattern), period)

    def test_choose_algorithm(self):
        expected = {
            "a": "KMP", "정렬": "KMP",              # 1~2자 → KMP
            "====": "KMP", "abab": "KMP", "하하하하": "KMP",  # 반복 검색어 → KMP
            "abcab": "Boyer-Moore",                 # 일부만 겹침 → 반복 아님
            "퀵정렬": "Boyer-Moore", "알고리즘": "Boyer-Moore", "이진 탐색 트리": "Boyer-Moore",
        }
        for pattern, name in expected.items():
            with self.subTest(pattern=pattern):
                chosen, reason = choose_algorithm(pattern)
                self.assertEqual(chosen, name)
                self.assertIn(chosen, ALGORITHMS)
                self.assertTrue(reason)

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
