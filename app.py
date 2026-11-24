"""StudyFinder: 학습자료 통합 검색 및 알고리즘 비교 (Streamlit)."""
from datetime import date
from hashlib import sha256
from pathlib import Path

import pandas as pd
import streamlit as st

from algorithms import ALGORITHMS
from experiments import compare_all, run_search
from pdf_reader import SUPPORTED, extract_document
from ranking import merge_sort_results, priority_score

st.set_page_config(page_title="StudyFinder", page_icon="📚", layout="wide", initial_sidebar_state="expanded")

st.markdown("""
<style>
.block-container {padding-top: 2rem; max-width: 1150px;}
h1, h2, h3 {color: #17324F;}
.stButton > button[kind="primary"] {background: #1F5B9A; border-color: #1F5B9A;}
</style>
""", unsafe_allow_html=True)

if "documents" not in st.session_state:
    st.session_state.documents = {}
if "search_result" not in st.session_state:
    st.session_state.search_result = None
if "benchmark_result" not in st.session_state:
    st.session_state.benchmark_result = None


def current_documents():
    return list(st.session_state.documents.values())


def display_page(p):
    return f"{p}페이지" if p is not None else "텍스트 파일"


def search_and_rank(keyword: str, name: str):
    results, metric = run_search(current_documents(), keyword, name)
    for result in results:
        score, breakdown = priority_score(result["title_match"], result["frequency"], result["exam_date"])
        result["score"] = score
        result["score_parts"] = breakdown
    return merge_sort_results(results), metric


with st.sidebar:
    st.title("📚 StudyFinder")
    st.caption("대학생 학습자료 통합 검색")
    st.divider()
    menu = st.radio("메뉴", ["🔍 학습자료 검색", "📁 자료 관리", "📊 알고리즘 성능 비교"])
    st.divider()
    st.metric("등록된 자료", len(st.session_state.documents))
    st.caption("알고리즘 3조 · Python + Streamlit")


if menu == "📁 자료 관리":
    st.title("📁 학습자료 관리")
    st.write("실제 강의자료를 등록하고, 과목 및 시험일을 설정하세요. 업로드한 자료는 현재 브라우저 세션에만 유지됩니다.")
    with st.form("upload_form", clear_on_submit=False):
        files = st.file_uploader("학습자료 선택", type=sorted(ext.lstrip(".") for ext in SUPPORTED), accept_multiple_files=True)
        col1, col2 = st.columns(2)
        with col1:
            subject = st.text_input("과목명", value="미지정", help="이번에 업로드하는 파일들에 동일하게 적용됩니다.")
        with col2:
            add_exam = st.checkbox("시험일 설정", value=False)
            exam_date = st.date_input("시험일", value=date.today()) if add_exam else None
        submit = st.form_submit_button("➕ 자료 등록", type="primary")
    if submit:
        if not files:
            st.warning("먼저 파일을 선택해 주세요.")
        else:
            added = 0
            for file in files:
                try:
                    content = file.getvalue()
                    if len(content) > 25 * 1024 * 1024:
                        st.warning(f"{file.name}: 25MB 초과로 건너뜁니다.")
                        continue
                    pages, warning = extract_document(file.name, content)
                    doc_id = sha256(file.name.encode("utf-8") + b"\x00" + content).hexdigest()[:20]
                    st.session_state.documents[doc_id] = {
                        "id": doc_id, "filename": file.name, "subject": subject.strip() or "미지정",
                        "exam_date": exam_date, "pages": pages, "size": len(content)
                    }
                    added += 1
                    if warning:
                        st.warning(f"{file.name}: {warning}")
                except Exception as exc:
                    st.error(f"{file.name}: 읽기 실패 ({exc})")
            if added:
                st.session_state.search_result = None
                st.session_state.benchmark_result = None
                st.success(f"{added}개 파일을 등록·갱신했습니다.")
    st.divider()
    st.subheader("등록된 자료")
    docs = current_documents()
    if not docs:
        st.info("아직 등록된 자료가 없습니다.")
    else:
        st.dataframe([{"파일명": d["filename"], "과목": d["subject"],
                       "시험일": d["exam_date"].isoformat() if d["exam_date"] else "미설정",
                       "페이지/단위": len(d["pages"]), "크기(KB)": round(d["size"]/1024, 1)} for d in docs],
                     hide_index=True, use_container_width=True)
        labels = {d["id"]: f'{d["filename"]} · {d["subject"]} ({d["id"][:6]})' for d in docs}
        remove_id = st.selectbox("삭제할 자료", options=list(labels), format_func=lambda k: labels[k])
        if st.button("선택한 자료 삭제"):
            st.session_state.documents.pop(remove_id, None)
            st.session_state.search_result = None
            st.session_state.benchmark_result = None
            st.rerun()
        if st.button("전체 자료 삭제"):
            st.session_state.documents = {}
            st.session_state.search_result = None
            st.session_state.benchmark_result = None
            st.rerun()

elif menu == "🔍 학습자료 검색":
    st.title("🔍 학습자료 통합 검색")
    st.caption("실제 학습자료에서 검색어를 찾고, 우선순위 점수에 따라 결과를 정렬합니다.")
    with st.form("search_form"):
        keyword = st.text_input("검색어", placeholder="예: 이진 탐색 트리")
        algorithm = st.selectbox("문자열 탐색 알고리즘", list(ALGORITHMS), index=0)
        submitted = st.form_submit_button("🔍 검색하기", type="primary")
    if submitted:
        if not current_documents():
            st.warning("먼저 '자료 관리'에서 파일을 등록해 주세요.")
            st.session_state.search_result = None
        elif not keyword.strip():
            st.warning("검색어를 입력해 주세요.")
            st.session_state.search_result = None
        else:
            ranked, metric = search_and_rank(keyword.strip(), algorithm)
            st.session_state.search_result = {"keyword": keyword.strip(), "algorithm": algorithm,
                                               "ranked": ranked, "metric": metric}
    found = st.session_state.search_result
    if found:
        st.divider()
        st.subheader(f'검색 결과: "{found["keyword"]}"')
        ranked, metric = found["ranked"], found["metric"]
        a, b, c = st.columns(3)
        a.metric("검색된 파일", f"{len(ranked)}개")
        b.metric("탐색 수행시간", f'{metric["elapsed_ms"]:.3f} ms')
        c.metric("문자 비교 횟수", f'{metric["comparisons"]:,}회')
        st.caption("탐색 수행시간은 파일 로딩·PDF 추출·관련도 정렬 시간을 제외한 측정값이며, 파일명 검색은 포함합니다.")
        if not ranked:
            st.info("검색 결과가 없습니다. 자료 내용 또는 검색어의 띄어쓰기를 확인해 주세요.")
        for index, result in enumerate(ranked, start=1):
            st.markdown(f'**{index}. 📄 {result["filename"]}** · 우선순위 **{result["score"]}점**')
            st.caption(f'과목: {result["subject"]} | 본문 등장 {result["frequency"]}회'
                       f' | 점수 구성: 제목 {result["score_parts"]["파일명"]}+'
                       f'본문 {result["score_parts"]["본문"]}+'
                       f'시험 {result["score_parts"]["시험"]}')
            if result["title_match"]:
                st.write("파일명에서 검색어 발견")
            if result["matches"]:
                with st.expander("검색 위치 및 문맥 보기"):
                    for match in result["matches"]:
                        st.write(f'**{display_page(match["page"])}** · {match["count"]}회'
                                 f' · 시작 인덱스: {", ".join(map(str, match["positions"][:12]))}'
                                 + (" …" if len(match["positions"]) > 12 else ""))
                        st.caption(match["snippet"])
            st.divider()

else:
    st.title("📊 문자열 탐색 알고리즘 성능 비교")
    st.write("동일한 원문과 검색어에 4가지 알고리즘을 각각 적용하고, 5회 반복 실행시간의 중앙값을 비교합니다.")
    st.info("Brute Force / Rabin-Karp / KMP / Boyer-Moore(불일치 문자 규칙 적용 버전)")
    with st.form("benchmark_form"):
        keyword = st.text_input("비교할 검색어", placeholder="예: 알고리즘")
        submit = st.form_submit_button("📊 성능 비교 실행", type="primary")
    if submit:
        if not current_documents():
            st.warning("먼저 학습자료를 등록해 주세요.")
            st.session_state.benchmark_result = None
        elif not keyword.strip():
            st.warning("검색어를 입력해 주세요.")
            st.session_state.benchmark_result = None
        else:
            with st.spinner("동일 데이터로 알고리즘별 반복 실험을 진행 중입니다..."):
                rows, consistent = compare_all(current_documents(), keyword.strip(), repeats=5)
            st.session_state.benchmark_result = {"keyword": keyword.strip(), "rows": rows, "consistent": consistent}
    benchmark = st.session_state.benchmark_result
    if benchmark:
        st.subheader(f'검색어: "{benchmark["keyword"]}"')
        if benchmark["consistent"]:
            st.success("정확성 검증 통과: 네 알고리즘의 모든 검색 위치가 일치합니다.")
        else:
            st.error("정확성 검증 실패: 알고리즘별 검색 위치가 일치하지 않습니다. 구현을 확인하세요.")
        df = pd.DataFrame(benchmark["rows"])
        st.dataframe(df, hide_index=True, use_container_width=True)
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("**실행시간 비교 (ms)**")
            st.bar_chart(df.set_index("알고리즘")["시간(ms)"])
        with c2:
            st.markdown("**문자 비교 횟수**")
            st.bar_chart(df.set_index("알고리즘")["문자 비교 횟수"])
        st.caption("참고: KMP 비교 횟수에는 실패 함수(LPS) 구축 시 문자 비교가 포함됩니다."
                   " Rabin-Karp 비교 횟수는 해시 일치 후보의 문자 검증만 집계하며 해시 연산 횟수는 포함되지 않습니다."
                   " 따라서 '문자 비교 횟수'만으로 전체 연산량을 단정할 수 없습니다.")
        st.download_button("⬇️ 결과 CSV 다운로드", data=df.to_csv(index=False).encode("utf-8-sig"),
                           file_name="studyfinder_benchmark.csv", mime="text/csv")
