"""문자열 탐색 성능 측정. PDF 디코딩 시간은 포함하지 않음."""
from time import perf_counter
from statistics import median
from algorithms import ALGORITHMS


def run_search(documents: list[dict], keyword: str, algorithm_name: str) -> tuple[list[dict], dict]:
    """문서 제목/본문 검색. 페이지별 발견 위치와 비교횟수 반환."""
    fn = ALGORITHMS[algorithm_name]
    results = []
    comparisons = 0
    start = perf_counter()
    for doc in documents:
        title_positions, title_comps = fn(doc["filename"], keyword)
        comparisons += title_comps
        matches = []
        frequency = 0
        for page in doc["pages"]:
            positions, comps = fn(page["text"], keyword)
            comparisons += comps
            frequency += len(positions)
            if positions:
                offset = positions[0]
                snippet = page["text"][max(0, offset - 36):offset + len(keyword) + 55]
                snippet = " ".join(snippet.split())
                matches.append({"page": page["page"], "count": len(positions), "positions": positions, "snippet": snippet})
        if title_positions or frequency:
            results.append({"doc_id": doc["id"], "filename": doc["filename"],
                            "subject": doc["subject"], "frequency": frequency,
                            "title_match": bool(title_positions), "matches": matches,
                            "exam_date": doc.get("exam_date")})
    elapsed_ms = (perf_counter() - start) * 1000
    return results, {"algorithm": algorithm_name, "elapsed_ms": elapsed_ms,
                     "comparisons": comparisons, "documents": len(results)}


def compare_all(documents: list[dict], keyword: str, repeats: int = 5) -> tuple[list[dict], bool]:
    """각 알고리즘 5회 반복, 중앙값 측정 및 검색 위치 전체 일치 여부 확인."""
    rows = []
    canonical = None
    consistent = True
    for name in ALGORITHMS:
        times = []
        result = None
        comparisons = 0
        for _ in range(repeats):
            result, metric = run_search(documents, keyword, name)
            times.append(metric["elapsed_ms"])
            comparisons = metric["comparisons"]
        signature = tuple((r["doc_id"], r["title_match"], tuple((m["page"], tuple(m["positions"])) for m in r["matches"])) for r in result)
        if canonical is None:
            canonical = signature
        elif signature != canonical:
            consistent = False
        rows.append({"알고리즘": name, "시간(ms)": round(median(times), 4),
                     "문자 비교 횟수": comparisons,
                     "검색 문서 수": len(result)})
    return rows, consistent
