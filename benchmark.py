"""실제 학습자료로 4개 문자열 탐색 알고리즘을 비교하는 실험 스크립트.

실험 A  데이터 크기 : 전체 텍스트 길이(포함 문서 수)만 바꾸고 검색어는 고정
실험 B  검색어 길이 : 텍스트를 고정하고 검색어 길이만 바꿈 (짧은 단어 ~ 긴 문장)
실험 C  등장 빈도   : 텍스트와 검색어 길이를 고정하고 등장 횟수만 바꿈
실험 C-2 (보조)     : 실제 자료에 없는 높은 빈도를 보기 위해, 검색어를 텍스트에 k번 덮어써서 빈도를 인위적으로 조절

각 측정에서 정확성(기준 결과와 위치 일치 여부), 수행시간(중앙값), 문자 비교 횟수를 기록한다.

사용법 (algorithm-team3 폴더에서):
    python benchmark.py --data <자료 폴더>
    python benchmark.py --data <폴더1> <폴더2>          # 여러 폴더를 합쳐서 실험
    python benchmark.py --data <자료 폴더> --quick      # 빠르게 한 번 돌려보기
결과는 benchmark_results/ 에 CSV와 그래프(PNG)로 저장된다.
"""
from __future__ import annotations

import argparse
import csv
import gc
import random
import sys
from collections import Counter
from pathlib import Path
from statistics import mean, median
from time import perf_counter_ns

from algorithms import ALGORITHMS
from pdf_reader import SUPPORTED, extract_document

ALGO_NAMES = list(ALGORITHMS)  # Brute Force, Rabin-Karp, KMP, Boyer-Moore
SKIP_DIRS = {"__pycache__", "venv", "env", "node_modules", "benchmark_results"}


# ---------------------------------------------------------------- 데이터 준비
def load_documents(folder: Path) -> list[tuple[str, str]]:
    """폴더(하위 폴더 포함)의 지원 파일을 읽어 (파일명, 전체 텍스트) 목록으로 반환."""
    docs = []
    for path in sorted(folder.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in SUPPORTED or path.name.startswith("~$"):
            continue
        # 가상환경, 캐시, 숨김 폴더 안의 파일은 학습자료가 아니므로 제외
        if any(part.startswith(".") or part in SKIP_DIRS for part in path.relative_to(folder).parts[:-1]):
            continue
        try:
            pages, warning = extract_document(path.name, path.read_bytes())
        except Exception as exc:  # 암호화 PDF 등은 건너뜀
            print(f"  [건너뜀] {path.name}: {exc}")
            continue
        text = "\n".join(p["text"] for p in pages)
        if not text.strip():
            print(f"  [건너뜀] {path.name}: {warning or '텍스트 없음'}")
            continue
        docs.append((path.name, text))
    return docs


def reference_positions(text: str, pattern: str) -> list[int]:
    """정확성 검증용 기준 답: 파이썬 내장 str.find로 겹치는 일치까지 전부 찾는다."""
    positions, start = [], text.find(pattern)
    while start != -1:
        positions.append(start)
        start = text.find(pattern, start + 1)
    return positions


def is_word_char(ch: str) -> bool:
    return ch.isalnum()


def is_hangul(ch: str) -> bool:
    return "가" <= ch <= "힣"


def is_latin(ch: str) -> bool:
    return ch.isascii() and ch.isalnum()


CHARSETS = {"hangul": is_hangul, "latin": is_latin, "any": is_word_char}


# ---------------------------------------------------------------- 측정
def measure(text: str, pattern: str, repeats: int) -> list[dict]:
    """4개 알고리즘을 같은 (text, pattern)에 대해 측정. 1회 워밍업 후 repeats회 반복."""
    expected = reference_positions(text, pattern)
    rows = []
    for name in ALGO_NAMES:
        fn = ALGORITHMS[name]
        positions, comparisons = fn(text, pattern)  # 워밍업 + 정확성 확인
        correct = positions == expected
        times_ms = []
        gc_was_enabled = gc.isenabled()
        gc.disable()
        try:
            for _ in range(repeats):
                start = perf_counter_ns()
                fn(text, pattern)
                times_ms.append((perf_counter_ns() - start) / 1e6)
        finally:
            if gc_was_enabled:
                gc.enable()
        rows.append({
            "알고리즘": name,
            "정확성": "일치" if correct else "불일치",
            "시간_중앙값(ms)": round(median(times_ms), 4),
            "시간_최소(ms)": round(min(times_ms), 4),
            "시간_최대(ms)": round(max(times_ms), 4),
            "비교횟수": comparisons,
            "등장횟수": len(expected),
        })
    return rows


# ---------------------------------------------------------------- 실험 A: 데이터 크기
def pick_keyword(text: str, length: int = 4) -> str:
    """작은 구간에서도 여러 번 나오는 단어형(문자/숫자만) 검색어를 자동 선택."""
    counts = Counter(
        text[i:i + length] for i in range(len(text) - length + 1)
        if all(is_word_char(c) for c in text[i:i + length])
    )
    if not counts:
        raise SystemExit("검색어를 자동으로 고를 수 없습니다. --keyword 로 직접 지정해 주세요.")
    return counts.most_common(1)[0][0]


def size_steps(total: int, smallest: int, max_size: int | None) -> list[int]:
    limit = min(total, max_size) if max_size else total
    sizes, size = [], smallest
    while size < limit:
        sizes.append(size)
        size *= 2
    sizes.append(limit)
    return sizes


def experiment_a(docs, corpus, args) -> list[dict]:
    starts, pos = [], 0  # 각 문서가 시작하는 위치 (포함 문서 수 계산용)
    for _, text in docs:
        starts.append(pos)
        pos += len(text) + 1

    sizes = size_steps(len(corpus), args.min_size, args.max_size)
    keyword = args.keyword or pick_keyword(corpus[:sizes[0]])
    print(f"\n[실험 A] 데이터 크기 변화 | 고정 검색어: '{keyword}' (길이 {len(keyword)})")
    rows = []
    for size in sizes:
        text = corpus[:size]
        doc_count = sum(1 for s in starts if s < size)  # 일부만 포함된 문서도 1개로 셈
        for r in measure(text, keyword, args.repeats):
            rows.append({"실험": "A", "텍스트길이": size, "포함문서수": doc_count,
                         "검색어": keyword, "검색어길이": len(keyword), **r})
        print(f"  {size:>9,}자 (문서 {doc_count}개) 완료")
    return rows


# ---------------------------------------------------------------- 실험 B: 검색어 길이
def sample_patterns(text: str, length: int, count: int, rng: random.Random) -> list[str]:
    """실제 텍스트에서 단어 시작 위치부터 길이 length인 부분 문자열을 뽑는다.
    (줄바꿈이 없고 앞뒤가 공백이 아닌 것만 → '단어'나 '문장 조각'처럼 보이는 검색어)"""
    starts = [i for i in range(len(text) - length + 1)
              if is_word_char(text[i]) and (i == 0 or not is_word_char(text[i - 1]))]
    rng.shuffle(starts)
    chosen: list[str] = []
    for i in starts:
        piece = text[i:i + length]
        if "\n" in piece or "\r" in piece or piece[-1].isspace() or "  " in piece:
            continue
        if piece not in chosen:
            chosen.append(piece)
        if len(chosen) == count:
            break
    return chosen


def experiment_b(corpus, args) -> list[dict]:
    text = corpus[:args.fixed_size]
    rng = random.Random(args.seed)
    print(f"\n[실험 B] 검색어 길이 변화 | 고정 텍스트: {len(text):,}자, 길이당 검색어 {args.samples}개")
    rows = []
    for length in args.lengths:
        patterns = sample_patterns(text, length, args.samples, rng)
        if not patterns:
            print(f"  길이 {length}: 조건에 맞는 검색어가 없어 건너뜀")
            continue
        for pattern in patterns:
            for r in measure(text, pattern, args.repeats):
                rows.append({"실험": "B", "텍스트길이": len(text), "검색어": pattern,
                             "검색어길이": length, **r})
        print(f"  길이 {length:>3}: {len(patterns)}개 완료 (예: '{patterns[0]}')")
    return rows


# ---------------------------------------------------------------- 실험 C: 등장 빈도
def pick_by_frequency(text: str, length: int, targets: list[int], rng: random.Random,
                      charset: str) -> list[str]:
    """길이와 문자 종류가 같은 부분 문자열 중 등장 횟수가 목표값에 가장 가까운 것을 고른다.
    문자 종류를 하나로 맞추는 이유: 파이썬에서는 한글 문자 비교가 영문보다 느려서,
    섞여 있으면 빈도가 아니라 문자 종류 때문에 시간이 달라질 수 있다."""
    allowed = CHARSETS[charset]
    counts = Counter(
        text[i:i + length] for i in range(len(text) - length + 1)
        if all(allowed(c) for c in text[i:i + length])
    )
    if not counts:
        raise SystemExit(f"'{charset}' 문자로만 된 길이 {length} 검색어가 자료에 없습니다. --freq-charset 을 바꿔 주세요.")
    chosen: list[str] = []
    for target in targets:
        if target == 0:
            alphabet = sorted({c for c in text if allowed(c)})
            for _ in range(10_000):  # 텍스트에 쓰인 문자로 만들었지만 한 번도 안 나오는 검색어
                candidate = "".join(rng.choice(alphabet) for _ in range(length))
                if candidate not in text:
                    chosen.append(candidate)
                    break
            continue
        best = min((p for p in counts if p not in chosen),
                   key=lambda p: (abs(counts[p] - target), p), default=None)
        if best is None:
            continue
        # 목표값과 너무 다르면(절반~2배 밖) 실제 자료에 그런 빈도가 없는 것이므로 제외
        if not (target / 2 <= counts[best] <= target * 2):
            print(f"  등장 {target}회 근처 검색어 없음 (가장 가까운 값 {counts[best]}회) → 제외")
            continue
        chosen.append(best)
    return chosen


def experiment_c(corpus, args) -> list[dict]:
    text = corpus[:args.fixed_size]
    rng = random.Random(args.seed)
    print(f"\n[실험 C] 등장 빈도 변화 | 고정 텍스트: {len(text):,}자, "
          f"검색어 길이 {args.freq_length}, 문자 종류 {args.freq_charset}")
    patterns = pick_by_frequency(text, args.freq_length, args.frequencies, rng, args.freq_charset)
    # 첫 측정만 느리게 나오는 것을 막기 위한 예열 (결과는 버림)
    if patterns:
        measure(text, patterns[0], 1)
    rows = []
    for pattern in patterns:
        result = measure(text, pattern, args.repeats)
        for r in result:
            rows.append({"실험": "C", "텍스트길이": len(text), "검색어": pattern,
                         "검색어길이": len(pattern), **r})
        print(f"  '{pattern}': 등장 {result[0]['등장횟수']}회 완료")
    return rows


# ---------------------------------------------------------------- 실험 C-2: 빈도 인위 조절 (보조)
def inject_pattern(text: str, pattern: str, count: int, rng: random.Random) -> str:
    """텍스트 길이는 그대로 두고, 겹치지 않는 count개 위치의 글자를 pattern으로 덮어쓴다.
    (끼워 넣으면 텍스트가 길어져 '데이터 크기'까지 바뀌므로 덮어쓰기 방식을 쓴다.)"""
    m = len(pattern)
    slots = len(text) // m
    if count > slots:
        raise ValueError(f"등장 {count}회는 텍스트 길이에 비해 너무 많습니다 (최대 {slots}회).")
    chars = list(text)
    for slot in rng.sample(range(slots), count):
        chars[slot * m:slot * m + m] = pattern
    return "".join(chars)


def experiment_c2(corpus, args) -> list[dict]:
    """실제 자료에는 수백 회 이상 나오는 검색어가 없어서, 빈도를 인위적으로 높인 보조 실험."""
    base = corpus[:args.fixed_size]
    rng = random.Random(args.seed)
    pattern = pick_by_frequency(base, args.freq_length, [0], rng, args.freq_charset)[0]  # 원래는 0회인 검색어
    print(f"\n[실험 C-2 보조] 빈도 인위 조절 | 고정 텍스트: {len(base):,}자, 검색어 '{pattern}'을 k번 덮어쓰기")
    measure(base, pattern, 1)  # 예열
    rows = []
    for count in args.inject_counts:
        try:
            text = inject_pattern(base, pattern, count, random.Random(args.seed + count))
        except ValueError as exc:
            print(f"  {exc} → 제외")
            continue
        result = measure(text, pattern, args.repeats)
        share = result[0]["등장횟수"] * len(pattern) / len(text) * 100
        for r in result:
            rows.append({"실험": "C-2", "텍스트길이": len(text), "검색어": pattern,
                         "검색어길이": len(pattern), "목표등장횟수": count,
                         "검색어가_차지하는_비율(%)": round(share, 2), **r})
        print(f"  등장 {result[0]['등장횟수']:>6,}회 (텍스트의 {share:.1f}%) 완료")
    return rows


# ---------------------------------------------------------------- 저장 / 그래프
def save_csv(rows: list[dict], path: Path) -> None:
    if not rows:
        return
    fields = list(dict.fromkeys(k for r in rows for k in r))
    with path.open("w", newline="", encoding="utf-8-sig") as f:  # 엑셀에서 한글 깨짐 방지
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def setup_korean_font(plt) -> None:
    from matplotlib import font_manager
    available = {f.name for f in font_manager.fontManager.ttflist}
    for name in ("AppleGothic", "Apple SD Gothic Neo", "Malgun Gothic", "NanumGothic", "Noto Sans CJK KR"):
        if name in available:
            plt.rcParams["font.family"] = name
            break
    plt.rcParams["axes.unicode_minus"] = False


def aggregate(rows: list[dict], x_key: str) -> dict[str, list[tuple[float, float, float]]]:
    """알고리즘별로 x값마다 (x, 평균 시간, 평균 비교횟수)를 모은다."""
    grouped: dict[tuple[str, float], list[dict]] = {}
    for r in rows:
        grouped.setdefault((r["알고리즘"], r[x_key]), []).append(r)
    series: dict[str, list[tuple[float, float, float]]] = {name: [] for name in ALGO_NAMES}
    for (name, x), items in sorted(grouped.items(), key=lambda kv: kv[0][1]):
        series[name].append((x, mean(i["시간_중앙값(ms)"] for i in items),
                             mean(i["비교횟수"] for i in items)))
    return series


def plot(rows: list[dict], x_key: str, x_label: str, title: str, path: Path, xscale: str) -> None:
    if not rows:
        return
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    setup_korean_font(plt)

    series = aggregate(rows, x_key)
    fig, axes = plt.subplots(1, 3, figsize=(18, 5), gridspec_kw={"width_ratios": [1, 1, 0.95]})
    # 값이 거의 같은 선(예: Brute Force와 KMP)이 겹쳐도 보이도록
    # 먼저 그리는 선은 굵게, 나중 선은 가늘고 다른 모양(점선 등)으로 그린다.
    styles = [  # (마커, 선 모양, 선 굵기, 마커 크기)
        ("o", "-", 5.0, 10),
        ("s", "--", 3.0, 7),
        ("^", "-.", 2.0, 6),
        ("D", ":", 2.0, 5),
    ]
    xs = sorted({p[0] for pts in series.values() for p in pts})
    for idx, (metric, ylabel) in enumerate([(1, "수행시간 (ms, 중앙값)"), (2, "비교 횟수 (전처리 포함)")]):
        ax = axes[idx]
        for z, ((marker, ls, lw, ms), name) in enumerate(zip(styles, ALGO_NAMES)):
            pts = series[name]
            ax.plot([p[0] for p in pts], [p[metric] for p in pts], marker=marker, linestyle=ls,
                    linewidth=lw, markersize=ms, alpha=0.85, zorder=2 + z, label=name)
        if xscale == "symlog":
            ax.set_xscale("symlog", linthresh=1)
        else:
            ax.set_xscale(xscale)
        # 눈금은 실제 측정한 x값만 표시 (로그 눈금 글자 겹침 방지)
        if xscale != "linear":
            ax.minorticks_off()
            ax.set_xticks(xs)
            ax.set_xticklabels([f"{int(x):,}" for x in xs], rotation=40 if len(xs) > 6 else 0,
                               ha="right" if len(xs) > 6 else "center")
        else:
            ax.xaxis.set_major_formatter(lambda x, _: f"{int(x):,}")
        ax.set_xlabel(x_label)
        ax.set_ylabel(ylabel)
        ax.grid(True, alpha=0.3)
        ax.legend()

    # 세 번째 칸: 비교 횟수 표 (그래프에서 겹친 값도 숫자로 확인)
    table_ax = axes[2]
    table_ax.axis("off")
    lookup = {(name, p[0]): p[2] for name in ALGO_NAMES for p in series[name]}
    short = {"Brute Force": "BF", "Rabin-Karp": "RK", "KMP": "KMP", "Boyer-Moore": "BM"}
    cell_text = [[f"{int(x):,}"] + [f"{lookup[(n, x)]:,.0f}" if (n, x) in lookup else "-" for n in ALGO_NAMES]
                 for x in xs]
    table = table_ax.table(cellText=cell_text, colLabels=[x_label.split(" (")[0]] + [short[n] for n in ALGO_NAMES],
                           loc="center", cellLoc="right")
    table.auto_set_font_size(False)
    table.set_fontsize(9)
    table.scale(1, 1.5)
    table_ax.set_title("비교 횟수 (전처리 포함)", fontsize=11)
    fig.suptitle(title)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def print_summary(name: str, rows: list[dict]) -> None:
    if not rows:
        return
    wrong = [r for r in rows if r["정확성"] != "일치"]
    totals = {a: sum(r["시간_중앙값(ms)"] for r in rows if r["알고리즘"] == a) for a in ALGO_NAMES}
    ranking = " < ".join(f"{a}({t:.1f}ms)" for a, t in sorted(totals.items(), key=lambda kv: kv[1]))
    print(f"  {name}: 정확성 {'모두 일치' if not wrong else f'불일치 {len(wrong)}건!'} | 총 시간 순위: {ranking}")


# ---------------------------------------------------------------- main
def parse_args(argv=None):
    p = argparse.ArgumentParser(description="실제 학습자료로 문자열 탐색 알고리즘 실험(A/B/C + 보조 실험 C-2) 실행")
    p.add_argument("--data", type=Path, nargs="+", default=[Path("data")],
                   help="자료 폴더 (여러 개 가능, PDF/TXT/MD/코드, 하위 폴더 포함)")
    p.add_argument("--out", type=Path, default=Path("benchmark_results"), help="결과 저장 폴더")
    p.add_argument("--repeats", type=int, default=5, help="측정 반복 횟수 (워밍업 1회 별도)")
    p.add_argument("--seed", type=int, default=42, help="검색어 무작위 추출 시드 (같으면 같은 검색어)")
    p.add_argument("--experiments", default="ABCD",
                   help="실행할 실험 (A=크기, B=길이, C=빈도, D=빈도 인위 조절 보조 실험; 예: A, BC)")
    # 실험 A
    p.add_argument("--keyword", help="실험 A 고정 검색어 (생략 시 자료에서 자주 나오는 4글자 단어 자동 선택)")
    p.add_argument("--min-size", type=int, default=10_000, help="실험 A 최소 텍스트 길이(문자)")
    p.add_argument("--max-size", type=int, default=None, help="실험 A 최대 텍스트 길이 (생략 시 전체)")
    # 실험 B, C 공통
    p.add_argument("--fixed-size", type=int, default=200_000, help="실험 B/C 고정 텍스트 길이(문자)")
    # 실험 B
    p.add_argument("--lengths", type=int, nargs="+", default=[2, 4, 8, 16, 32, 64], help="실험 B 검색어 길이들")
    p.add_argument("--samples", type=int, default=5, help="실험 B 길이별 검색어 개수")
    # 실험 C
    p.add_argument("--freq-length", type=int, default=4, help="실험 C 고정 검색어 길이")
    p.add_argument("--frequencies", type=int, nargs="+", default=[0, 1, 5, 10, 50, 100, 500, 1000],
                   help="실험 C 목표 등장 횟수들")
    p.add_argument("--freq-charset", choices=list(CHARSETS), default="hangul",
                   help="실험 C 검색어 문자 종류 (hangul=한글만, latin=영문/숫자만, any=섞어도 됨)")
    p.add_argument("--inject-counts", type=int, nargs="+", default=[0, 10, 100, 1000, 3000, 10000, 20000],
                   help="실험 C-2(보조) 검색어를 덮어쓸 횟수들")
    p.add_argument("--quick", action="store_true", help="빠른 확인용 (반복 2회, 텍스트 축소)")
    args = p.parse_args(argv)
    if args.quick:
        args.repeats, args.samples = 2, 2
        args.fixed_size = min(args.fixed_size, 50_000)
        args.max_size = min(args.max_size or 100_000, 100_000)
    return args


def main(argv=None) -> None:
    args = parse_args(argv)
    docs = []
    for folder in args.data:
        if not folder.is_dir():
            sys.exit(f"자료 폴더가 없습니다: {folder}\n  --data 로 PDF/TXT가 들어 있는 폴더를 지정해 주세요.")
        print(f"자료 읽는 중: {folder}")
        docs += load_documents(folder)
    if not docs:
        sys.exit("읽을 수 있는 자료가 없습니다.")
    corpus = "\n".join(text for _, text in docs)
    print(f"문서 {len(docs)}개, 전체 {len(corpus):,}자")

    args.out.mkdir(parents=True, exist_ok=True)
    exps = args.experiments.upper()
    results = {}
    if "A" in exps:
        results["A"] = experiment_a(docs, corpus, args)
        save_csv(results["A"], args.out / "experiment_A_data_size.csv")
        plot(results["A"], "텍스트길이", "텍스트 길이 (문자 수)",
             "실험 A: 데이터 크기에 따른 탐색 비용", args.out / "experiment_A_data_size.png", "linear")
    if "B" in exps:
        results["B"] = experiment_b(corpus, args)
        save_csv(results["B"], args.out / "experiment_B_pattern_length.csv")
        plot(results["B"], "검색어길이", "검색어 길이 (문자 수, 로그 스케일)",
             "실험 B: 검색어 길이에 따른 탐색 비용 (길이별 평균)", args.out / "experiment_B_pattern_length.png", "log")
    if "C" in exps:
        results["C"] = experiment_c(corpus, args)
        save_csv(results["C"], args.out / "experiment_C_frequency.csv")
        plot(results["C"], "등장횟수", "등장 횟수 (symlog 스케일)",
             "실험 C: 등장 빈도에 따른 탐색 비용", args.out / "experiment_C_frequency.png", "symlog")
    if "D" in exps:
        results["C-2"] = experiment_c2(corpus, args)
        save_csv(results["C-2"], args.out / "experiment_C2_injected_frequency.csv")
        plot(results["C-2"], "등장횟수", "등장 횟수 (symlog 스케일)",
             "실험 C-2 (보조): 검색어를 인위적으로 k번 넣었을 때 탐색 비용",
             args.out / "experiment_C2_injected_frequency.png", "symlog")

    print("\n요약")
    for key, rows in results.items():
        print_summary(f"실험 {key}", rows)
    print(f"\n결과 저장 위치: {args.out.resolve()}")


if __name__ == "__main__":
    main()
