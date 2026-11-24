"""직접 구현한 정확한 부분 문자열 검색 (겹치는 일치도 반환)."""
from typing import Callable

SearchResult = tuple[list[int], int]  # 등장 위치, 문자 비교 횟수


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
    """Rolling hash 이후 해시가 일치하는 후보를 실제 문자로 검증."""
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


def boyer_moore(text: str, pattern: str) -> SearchResult:
    """Boyer-Moore의 bad-character heuristic 버전 (good-suffix는 미사용)."""
    n, m = len(text), len(pattern)
    positions: list[int] = []
    comparisons = 0
    if not m or m > n:
        return positions, comparisons
    last = {char: index for index, char in enumerate(pattern)}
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
            # 일치 후에도 이동 거리를 정해야 겹치는 일치를 놓치지 않는다.
            if shift + m < n:
                shift += max(1, m - last.get(text[shift + m], -1))
            else:
                shift += 1
        else:
            shift += max(1, j - last.get(text[shift + j], -1))
    return positions, comparisons


ALGORITHMS: dict[str, Callable[[str, str], SearchResult]] = {
    "Brute Force": brute_force,
    "Rabin-Karp": rabin_karp,
    "KMP": kmp,
    "Boyer-Moore": boyer_moore,
}
