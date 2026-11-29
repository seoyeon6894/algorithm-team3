"""재현 가능한 합성 텍스트 생성 → 기존 실험 A → 증가율 분석."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
import math
from pathlib import Path
import platform
import random
import subprocess
import sys

import benchmark


ROOT = Path(__file__).resolve().parent
WORDS = tuple("자료구조 배열 리스트 연결 포인터 정렬 탐색 그래프 정점 간선 트리 루트 "
              "재귀 반복 함수 변수 입력 출력 시간 공간 복잡도 비교 연산 분할 병합 "
              "동적 계획 최적 부분 문제 증명 귀납 조건 구현 성능 측정 실험 결과 "
              "수업 강의 연습 예제 설명 분석 과정 저장 메모리 처리 순서 선택 "
              "알림 고려 이론 구조 문자열 해시 충돌 인덱스 큐 스택".split())


def positive_int(value: str) -> int:
    number = int(value)
    if number <= 0:
        raise argparse.ArgumentTypeError("양의 정수여야 합니다.")
    return number


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--size", type=positive_int, default=10_000_000, help="전체 문자 수 (바이트 아님)")
    parser.add_argument("--min-size", type=positive_int, default=10_000, help="실험 A의 시작 문자 수")
    parser.add_argument("--keyword", default="알고리즘", help="고정 검색어 (공백 없는 문자열)")
    parser.add_argument("--block-size", type=positive_int, default=1_000, help="검색어를 한 번 넣는 블록 길이")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--repeats", type=positive_int, default=5)
    parser.add_argument("--out", type=Path, help="새 실행 폴더; 기존 폴더 덮어쓰기 금지")
    parser.add_argument("--generate-only", action="store_true", help="데이터와 메타데이터만 생성")
    args = parser.parse_args(argv)
    if not args.keyword or any(c.isspace() for c in args.keyword):
        parser.error("--keyword는 공백 없는 비어 있지 않은 문자열이어야 합니다.")
    if args.block_size < len(args.keyword) + 3:
        parser.error("--block-size는 검색어 길이 + 3 이상이어야 합니다.")
    if args.min_size > args.size:
        parser.error("--min-size는 --size 이하여야 합니다.")
    if len(args.keyword) > args.min_size:
        parser.error("검색어 길이는 --min-size 이하여야 합니다.")
    return args


def generate_corpus(path: Path, size: int, keyword: str, block_size: int, seed: int) -> str:
    """한 블록마다 새 단어열을 생성. 완전한 블록에는 검색어가 정확히 1회 등장."""
    rng = random.Random(seed)
    words = [word for word in WORDS if keyword not in word]
    if not words:
        raise ValueError("배경 텍스트를 만들 단어가 없습니다.")
    background_size = block_size - len(keyword) - 2
    word_count = background_size // (min(map(len, words)) + 1) + 2
    digest = hashlib.sha256()
    remaining = size
    with path.open("xb") as output:
        while remaining:
            background = " ".join(rng.choices(words, k=word_count))[:background_size]
            block = (background + " " + keyword + " ")[:remaining]
            encoded = block.encode("utf-8")
            output.write(encoded)
            digest.update(encoded)
            remaining -= len(block)
    return digest.hexdigest()


def scaling_rows(rows: list[dict]) -> list[dict]:
    """알고리즘별 n 정규화 비용, 인접 측정점 증가율, 동일 n에서의 순위."""
    output = []
    for name in benchmark.ALGO_NAMES:
        points = sorted((r for r in rows if r["알고리즘"] == name), key=lambda r: r["텍스트길이"])
        previous = None
        for row in points:
            n, elapsed = row["텍스트길이"], row["시간_중앙값(ms)"]
            peers = [r for r in rows if r["텍스트길이"] == n]
            bf_time = next(r["시간_중앙값(ms)"] for r in peers if r["알고리즘"] == "Brute Force")
            item = {
                "알고리즘": name, "텍스트길이": n, "시간_중앙값(ms)": elapsed,
                "비교횟수": row["비교횟수"], "등장횟수": row["등장횟수"],
                "시간_ns_per_char": elapsed * 1_000_000 / n,
                "비교횟수_per_char": row["비교횟수"] / n,
                "등장횟수_per_10000자": row["등장횟수"] * 10_000 / n,
                "시간순위": 1 + sum(r["시간_중앙값(ms)"] < elapsed for r in peers),
                "BF대비_속도배수": bf_time / elapsed if elapsed > 0 else "",
                "n증가배수": "", "시간증가배수": "", "비교횟수증가배수": "",
                "인접구간_시간지수": "",
            }
            if previous:
                n_ratio = n / previous["텍스트길이"]
                item["n증가배수"] = n_ratio
                if previous["시간_중앙값(ms)"] > 0 and elapsed > 0:
                    ratio = elapsed / previous["시간_중앙값(ms)"]
                    item["시간증가배수"] = ratio
                    item["인접구간_시간지수"] = math.log(ratio) / math.log(n_ratio)
                if previous["비교횟수"] > 0:
                    item["비교횟수증가배수"] = row["비교횟수"] / previous["비교횟수"]
            output.append(item)
            previous = row
    return output


def plot_scaling(rows: list[dict], path: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    sizes = sorted({r["텍스트길이"] for r in rows})
    for axis, metric, label in zip(axes, ["시간_중앙값(ms)", "비교횟수"],
                                   ["Time / time at smallest n", "Comparisons / comparisons at smallest n"]):
        for name in benchmark.ALGO_NAMES:
            points = sorted((r for r in rows if r["알고리즘"] == name), key=lambda r: r["텍스트길이"])
            baseline = points[0][metric]
            if baseline > 0:
                axis.loglog(sizes, [r[metric] / baseline for r in points], marker="o", label=name)
        axis.loglog(sizes, [n / sizes[0] for n in sizes], "k--", label="Linear reference: n / n0")
        axis.set(xlabel="Text length n (characters)", ylabel=label)
        axis.grid(True, alpha=0.3)
        axis.legend()
    fig.suptitle("Experiment A: growth with fixed pattern length m")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def write_json(path: Path, value: dict) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main(argv=None) -> None:
    args = parse_args(argv)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    out = (args.out or ROOT / "benchmark_results" / f"large_n_{stamp}").resolve()
    out.mkdir(parents=True, exist_ok=False)
    inputs = out / "input"
    inputs.mkdir()
    corpus_path = inputs / "corpus.txt"
    print(f"저장 위치: {out}\n합성 데이터 생성: {args.size:,}자", flush=True)
    digest = generate_corpus(corpus_path, args.size, args.keyword, args.block_size, args.seed)
    revision = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True)
    metadata = {
        "status": "generated", "created_at_utc": stamp,
        "parameters": {k: str(v) if isinstance(v, Path) else v for k, v in vars(args).items()},
        "corpus_path": str(corpus_path), "corpus_sha256": digest,
        "characters": args.size, "bytes": corpus_path.stat().st_size,
        "python": sys.version, "platform": platform.platform(), "processor": platform.processor(),
        "git_commit": revision.stdout.strip() if revision.returncode == 0 else None,
        "source_sha256": {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
                          for name in ["large_n_experiment.py", "benchmark.py", "algorithms.py", "pdf_reader.py"]},
        "packages": {name: importlib.metadata.version(name) for name in ["PyMuPDF", "matplotlib"]},
        "measurement": "existing benchmark.experiment_a / measure; one warmup; median of repeats",
        "synthetic": True,
    }
    metadata_path = out / "metadata.json"
    write_json(metadata_path, metadata)
    if args.generate_only:
        print("데이터 생성 완료", flush=True)
        return
    try:
        metadata["status"] = "running"
        write_json(metadata_path, metadata)
        docs = benchmark.load_documents(inputs)
        corpus = "\n".join(text for _, text in docs)
        if len(docs) != 1 or len(corpus) != args.size:
            raise RuntimeError("생성한 파일과 읽어들인 텍스트의 길이가 다릅니다.")
        args.max_size = args.size
        rows = benchmark.experiment_a(docs, corpus, args)
        benchmark.save_csv(rows, out / "experiment_A_data_size.csv")
        if any(r["정확성"] != "일치" for r in rows):
            raise RuntimeError("정확성 검증 실패: 원본 CSV를 확인하세요.")
        benchmark.save_csv(scaling_rows(rows), out / "scaling.csv")
        benchmark.plot(rows, "텍스트길이", "텍스트 길이 (문자 수)",
                       "실험 A: 합성 데이터 크기에 따른 탐색 비용", out / "experiment_A_data_size.png", "linear")
        plot_scaling(rows, out / "scaling.png")
        metadata.update(status="completed", finished_at_utc=datetime.now(timezone.utc).isoformat(),
                        measured_sizes=sorted({r["텍스트길이"] for r in rows}), all_correct=True)
        write_json(metadata_path, metadata)
        largest = sorted((r for r in rows if r["텍스트길이"] == args.size), key=lambda r: r["시간_중앙값(ms)"])
        print("\n최대 n에서 시간 순위 (이 합성 데이터에 한함):", flush=True)
        for row in largest:
            print(f"  {row['알고리즘']}: {row['시간_중앙값(ms)']:.4f} ms / {row['비교횟수']:,}회")
        print(f"결과 저장 완료: {out}", flush=True)
    except BaseException as exc:
        metadata.update(status="failed", error=f"{type(exc).__name__}: {exc}")
        write_json(metadata_path, metadata)
        raise


if __name__ == "__main__":
    main()
