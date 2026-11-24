"""중간발표의 가중치 설계안을 구현. 확정된 최적 가중치는 아님."""
from datetime import date


def priority_score(filename_match: bool, frequency: int, exam_date: date | None, today: date | None = None) -> tuple[int, dict]:
    today = today or date.today()
    title = 5 if filename_match else 0
    body = min(2 * frequency, 6)
    days_left = (exam_date - today).days if exam_date else None
    exam = 4 if days_left is not None and 0 <= days_left <= 7 else 0
    return title + body + exam, {"파일명": title, "본문": body, "시험": exam}


def merge_sort_results(items: list[dict]) -> list[dict]:
    """우선순위 점수 내림차순, 동점이면 입력 순서 유지 (stable)."""
    if len(items) < 2:
        return items[:]
    mid = len(items) // 2
    left, right = merge_sort_results(items[:mid]), merge_sort_results(items[mid:])
    result = []
    i = j = 0
    while i < len(left) and j < len(right):
        if left[i]["score"] >= right[j]["score"]:
            result.append(left[i]); i += 1
        else:
            result.append(right[j]); j += 1
    result.extend(left[i:])
    result.extend(right[j:])
    return result
