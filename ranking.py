
"""StudyFinder 검색 결과 우선순위 (1차 개선안).

파일명 35점 + 등장 빈도 최대 25점 + 검색 포함 페이지 최대 20점
+ 시험 시급성 최대 20점. 수치는 프로젝트 가설이며 실험으로 조정한다.
"""
from datetime import date


def priority_score(
    filename_match: bool,
    frequency: int,
    exam_date: date | None,
    today: date | None = None,
    matched_pages: int = 0,
) -> tuple[float, dict[str, float]]:
    today = today or date.today()
    frequency = max(0, frequency)
    matched_pages = max(0, matched_pages)

    title = 35.0 if filename_match else 0.0
    body_frequency = 25.0 * frequency / (frequency + 10)
    body_pages = 20.0 * matched_pages / (matched_pages + 3)
    days_left = (exam_date - today).days if exam_date else None

    if days_left is None or days_left < 0 or days_left > 14:
        exam = 0.0
    elif days_left <= 2:
        exam = 20.0
    elif days_left <= 4:
        exam = 15.0
    elif days_left <= 7:
        exam = 10.0
    else:
        exam = 5.0

    score = title + body_frequency + body_pages + exam

    return round(score, 2), {
        "파일명": title,
        "본문 빈도": round(body_frequency, 2),
        "포함 페이지": round(body_pages, 2),
        "시험": exam,
    }


def merge_sort_results(items: list[dict]) -> list[dict]:
    """본문 일치 여부 우선, 그다음 점수 내림차순으로 정렬"""

    if len(items) < 2:
        return items[:]

    mid = len(items) // 2

    left = merge_sort_results(items[:mid])
    right = merge_sort_results(items[mid:])

    result = []
    i = j = 0

    while i < len(left) and j < len(right):

        left_key = (
            left[i].get("frequency", 0) > 0,
            left[i]["score"]
        )

        right_key = (
            right[j].get("frequency", 0) > 0,
            right[j]["score"]
        )

        if left_key >= right_key:
            result.append(left[i])
            i += 1
        else:
            result.append(right[j])
            j += 1

    result.extend(left[i:])
    result.extend(right[j:])

    return result
