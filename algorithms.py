"""직접 구현한 정확한 부분 문자열 검색 (겹치는 일치도 반환).

비교 횟수 집계 기준 (네 알고리즘 공통):
- 전처리와 탐색 단계의 비교를 모두 포함한다.
- 문자 1개끼리 비교하면 1회로 센다.
  (KMP의 LPS 구성, Boyer-Moore의 good-suffix 표 구성도 포함)
- Rabin-Karp는 창(window)마다 하는 해시값 비교 1번도 1회로 센다.
- 해시 계산(산술 연산)과 bad-character 표 구성(사전 기록)은
  비교가 아니므로 세지 않는다.
"""
from typing import Callable

SearchResult = tuple[list[int], int]  # 등장 위치, 비교 횟수


def brute_force(text: str, pattern: str) -> SearchResult:
    n, m = len(text), len(pattern)
    positions: list[int] = []
    comparisons = 0
    if not m or m > n:
        return positions, comparisons
    for i in range(n - m + 1):
        for j in range(m):
            comparisons += 1
            if text[i + j] != pattern[j]:
                break
        else:
            positions.append(i)
    return positions, comparisons


def rabin_karp(text: str, pattern: str) -> SearchResult:
    """Rolling hash 이후 해시가 일치하는 후보를 실제 문자로 검증.
    비교 횟수 = 창마다 해시값 비교 1회 + 해시 일치 시 문자 검증 비교."""
    n, m = len(text), len(pattern)
    positions: list[int] = []
    comparisons = 0
    if not m or m > n:
        return positions, comparisons
    base, mod = 257, 1_000_000_007
    power = pow(base, m - 1, mod)
    pat_hash = win_hash = 0
    for j in range(m):
        pat_hash = (pat_hash * base + ord(pattern[j])) % mod
        win_hash = (win_hash * base + ord(text[j])) % mod
    for i in range(n - m + 1):
        comparisons += 1  # 해시값 비교
        if win_hash == pat_hash:
            for j in range(m):
                comparisons += 1
                if text[i + j] != pattern[j]:
                    break
            else:
                positions.append(i)
        if i < n - m:
            win_hash = (
                (win_hash - ord(text[i]) * power) * base + ord(text[i + m])
            ) % mod
    return positions, comparisons


def kmp(text: str, pattern: str) -> SearchResult:
    n, m = len(text), len(pattern)
    positions: list[int] = []
    comparisons = 0
    if not m or m > n:
        return positions, comparisons

    lps = [0] * m
    j = 0
    for i in range(1, m):
        while j > 0:
            comparisons += 1
            if pattern[i] == pattern[j]:
                break
            j = lps[j - 1]
        if j == 0:
            comparisons += 1
            is_equal = pattern[i] == pattern[j]
        else:
            is_equal = True  # 위 while에서 이미 일치 확인
        if is_equal:
            j += 1
            lps[i] = j

    j = 0
    for i in range(n):
        while j > 0:
            comparisons += 1
            if text[i] == pattern[j]:
                break
            j = lps[j - 1]
        if j == 0:
            comparisons += 1
            is_equal = text[i] == pattern[j]
        else:
            is_equal = True
        if is_equal:
            j += 1
            if j == m:
                positions.append(i - m + 1)
                j = lps[j - 1]
    return positions, comparisons


def _good_suffix_table(pattern: str) -> tuple[list[int], int]:
    """good-suffix 이동표와 구성 중 문자 비교 횟수.

    good_shift[j] = pattern[j:] (길이 m-j인 접미부)가 일치한 뒤
                    pattern[j-1]에서 불일치했을 때의 이동 거리.
    good_shift[0] = 패턴 전체가 일치한 뒤의 이동 거리 (겹치는 일치 탐색용).
    """
    m = len(pattern)
    comparisons = 0
    good_shift = [0] * (m + 1)
    border = [0] * (m + 1)  # border[i] = pattern[i:]의 가장 긴 경계가 시작하는 위치

    # 경우 1: 일치한 접미부가 패턴 안 다른 곳에 (앞 글자가 다르게) 또 나오는 경우
    i, j = m, m + 1
    border[i] = j
    while i > 0:
        while j <= m:
            comparisons += 1
            if pattern[i - 1] == pattern[j - 1]:
                break
            if good_shift[j] == 0:
                good_shift[j] = j - i
            j = border[j]
        i -= 1
        j -= 1
        border[i] = j

    # 경우 2: 일치한 접미부의 일부만 패턴의 접두부와 같은 경우
    j = border[0]
    for i in range(m + 1):
        if good_shift[i] == 0:
            good_shift[i] = j
        if i == j:
            j = border[j]
    return good_shift, comparisons


def boyer_moore(text: str, pattern: str) -> SearchResult:
    """Boyer-Moore: bad-character 규칙과 good-suffix 규칙 중 더 많이 이동하는 쪽을 택한다."""
    n, m = len(text), len(pattern)
    positions: list[int] = []
    comparisons = 0
    if not m or m > n:
        return positions, comparisons
    last = {char: index for index, char in enumerate(pattern)}  # bad-character 표
    good_shift, comparisons = _good_suffix_table(pattern)
    shift = 0
    while shift <= n - m:
        j = m - 1
        while j >= 0:
            comparisons += 1
            if pattern[j] != text[shift + j]:
                break
            j -= 1
        if j < 0:
            positions.append(shift)
            # 전체 일치 후에는 good-suffix 표로 이동해야 겹치는 일치를 놓치지 않는다.
            shift += good_shift[0]
        else:
            bad_char_shift = j - last.get(text[shift + j], -1)
            shift += max(good_shift[j + 1], bad_char_shift)
    return positions, comparisons


ALGORITHMS: dict[str, Callable[[str, str], SearchResult]] = {
    "Brute Force": brute_force,
    "Rabin-Karp": rabin_karp,
    "KMP": kmp,
    "Boyer-Moore": boyer_moore,
}


# ------------------------------------------------------------------ 자동 선택
# 성능 실험(benchmark.py) 결과를 근거로 검색어에 맞는 알고리즘을 고른다.
#  - 검색어 3자 이상: Boyer-Moore가 가장 빠름 (길수록 차이가 커짐)
#  - 검색어 1~2자: KMP가 가장 빠름 (Boyer-Moore는 건너뛸 거리가 짧아 오히려 느림)
#  - 같은 글자·묶음이 반복되는 검색어: KMP (Boyer-Moore는 겹친 일치마다 끝까지 비교해 크게 느려짐)
SHORT_PATTERN_MAX = 2  # 이 길이 이하면 KMP


def pattern_period(pattern: str) -> int:
    """검색어의 가장 짧은 반복 주기. KMP의 LPS 표 마지막 값으로 구한다.
    예: 'abab' → 2, 'aaaa' → 1, '알고리즘' → 4 (반복 없음)"""
    m = len(pattern)
    lps = [0] * m
    j = 0
    for i in range(1, m):
        while j > 0 and pattern[i] != pattern[j]:
            j = lps[j - 1]
        if pattern[i] == pattern[j]:
            j += 1
            lps[i] = j
    return m - lps[-1] if m else 0


def choose_algorithm(pattern: str) -> tuple[str, str]:
    """(선택한 알고리즘 이름, 선택 이유)를 반환."""
    m = len(pattern)
    if m <= SHORT_PATTERN_MAX:
        return "KMP", f"검색어가 {m}자로 짧아 KMP가 가장 빠름"
    period = pattern_period(pattern)
    if period <= m // 2:
        unit = pattern[:period]
        return "KMP", f"검색어가 '{unit}'의 반복이라 Boyer-Moore가 느려질 수 있어 KMP 사용"
    return "Boyer-Moore", f"검색어가 {m}자라 Boyer-Moore가 가장 빠름"
