
"""StudyFinder - 대학생 학습자료 통합 검색 시스템

기능
1. PDF 및 코드 파일 등록/삭제
2. 검색어에 맞춰 KMP / Boyer-Moore 중 빠른 알고리즘으로 자동 검색
3. 개선된 100점 기준 우선순위 정렬
4. 검색된 PDF 페이지 원본 미리보기
5. 알고리즘 실행시간 및 문자 비교 횟수 비교
"""

from datetime import date
from hashlib import sha256

import pandas as pd
import pymupdf
import streamlit as st

from algorithms import choose_algorithm
from experiments import compare_all, run_search
from pdf_reader import SUPPORTED, extract_document
from ranking import merge_sort_results, priority_score


# ============================================================
# 1. 기본 설정
# ============================================================

st.set_page_config(
    page_title="StudyFinder",
    page_icon="📚",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
        .block-container {
            padding-top: 2rem;
            max-width: 1200px;
        }

        h1, h2, h3 {
            color: #17324F;
        }

        .stButton > button[kind="primary"] {
            background-color: #1F5B9A;
            border-color: #1F5B9A;
        }
    </style>
    """,
    unsafe_allow_html=True,
)


# ============================================================
# 2. 세션 상태 초기화
# ============================================================

if "documents" not in st.session_state:
    st.session_state.documents = {}

if "search_result" not in st.session_state:
    st.session_state.search_result = None

if "benchmark_result" not in st.session_state:
    st.session_state.benchmark_result = None


# ============================================================
# 3. 공통 함수
# ============================================================

def current_documents():
    """현재 등록된 모든 문서를 반환한다."""
    return list(st.session_state.documents.values())


def display_page(page):
    """페이지 번호를 보기 좋은 문자열로 변환한다."""
    if page is None:
        return "텍스트 파일"
    return f"{page}페이지"


def search_and_rank(keyword, algorithm_name):
    """검색 알고리즘 실행 후 개선된 점수로 정렬한다."""

    # 기존 문자열 탐색 알고리즘 사용
    results, metric = run_search(
        current_documents(),
        keyword,
        algorithm_name,
    )

    # 검색된 문서에 우선순위 점수 부여
    for result in results:
        score, breakdown = priority_score(
            filename_match=result["title_match"],
            frequency=result["frequency"],
            exam_date=result["exam_date"],
            matched_pages=len(result["matches"]),
        )

        result["score"] = score
        result["score_parts"] = breakdown

    # 기존 Merge Sort 사용
    ranked_results = merge_sort_results(results)

    return ranked_results, metric


def render_pdf_page(pdf_bytes, page_number):
    """PDF 원본의 특정 페이지를 이미지로 변환한다."""

    with pymupdf.open(
        stream=pdf_bytes,
        filetype="pdf",
    ) as pdf:

        # PDF 내부 인덱스는 0부터 시작하므로 -1
        page = pdf.load_page(page_number - 1)

        # 화질을 높여 슬라이드 이미지 생성
        matrix = pymupdf.Matrix(2, 2)

        pixmap = page.get_pixmap(
            matrix=matrix,
            alpha=False,
        )

        return pixmap.tobytes("png")


def show_search_matches(result):
    """검색된 페이지 목록 및 원본 미리보기를 표시한다."""

    matches = result["matches"]

    if not matches:
        return

    doc_id = result["doc_id"]

    # 등록된 원본 문서 찾기
    document = st.session_state.documents.get(doc_id)

    with st.expander(
        "📖 검색된 페이지 및 원본 미리보기",
        expanded=False,
    ):

        st.markdown("#### 검색 위치")

        st.caption(
            "검색어가 발견된 페이지와 등장 횟수입니다. "
            "아래에서 페이지를 선택하면 원본 자료를 확인할 수 있습니다."
        )

        # 검색된 페이지 목록
        match_rows = []

        for match in matches:
            match_rows.append(
                {
                    "페이지": display_page(match["page"]),
                    "검색어 등장 횟수": match["count"],
                }
            )

        st.dataframe(
            pd.DataFrame(match_rows),
            hide_index=True,
            use_container_width=True,
            height=min(320, 40 + len(match_rows) * 36),
        )

        # 문서 정보가 없는 경우
        if document is None:
            st.warning("등록된 원본 문서를 찾을 수 없습니다.")
            return

        # PDF 원본 데이터
        pdf_bytes = document.get("pdf_bytes")

        # ----------------------------------------------------
        # PDF 파일: 원본 슬라이드 이미지 표시
        # ----------------------------------------------------

        if result["filename"].lower().endswith(".pdf"):

            if not pdf_bytes:
                st.info(
                    "이 PDF는 원본 미리보기 데이터가 없습니다. "
                    "'자료 관리'에서 파일을 다시 등록해 주세요."
                )
                return

            page_numbers = [
                match["page"]
                for match in matches
                if match["page"] is not None
            ]

            # 중복 페이지 번호 제거
            page_numbers = list(dict.fromkeys(page_numbers))

            if not page_numbers:
                st.info("미리보기할 페이지가 없습니다.")
                return

            st.markdown("#### 원본 PDF 미리보기")

            selected_page = st.selectbox(
                "확인할 페이지 선택",
                options=page_numbers,
                format_func=lambda p: f"{p}페이지",
                key=f"preview_page_{doc_id}",
            )

            try:
                image_bytes = render_pdf_page(
                    pdf_bytes,
                    selected_page,
                )

                st.image(
                    image_bytes,
                    caption=(
                        f"{result['filename']} "
                        f"- {selected_page}페이지"
                    ),
                    use_container_width=True,
                )

            except Exception as exc:
                st.error(
                    f"PDF 페이지를 표시하는 중 오류가 발생했습니다: {exc}"
                )

            # 원본 PDF 다운로드
            st.download_button(
                "⬇️ 원본 PDF 다운로드",
                data=pdf_bytes,
                file_name=result["filename"],
                mime="application/pdf",
                key=f"download_pdf_{doc_id}",
            )

        # ----------------------------------------------------
        # 일반 텍스트 및 코드 파일
        # ----------------------------------------------------

        else:
            st.markdown("#### 검색된 내용")

            for match in matches:
                st.write(
                    f"**{display_page(match['page'])}** "
                    f"· 검색어 {match['count']}회 발견"
                )

                # 코드/텍스트는 줄바꿈을 유지하여 표시
                st.code(
                    match["snippet"],
                    language=None,
                )


# ============================================================
# 4. 사이드바 메뉴
# ============================================================

with st.sidebar:

    st.title("📚 StudyFinder")

    st.caption("대학생 학습자료 통합 검색")

    st.divider()

    menu = st.radio(
        "메뉴",
        [
            "🔍 학습자료 검색",
            "📁 자료 관리",
            "📊 알고리즘 성능 비교",
        ],
    )

    st.divider()

    st.metric(
        "등록된 자료",
        len(st.session_state.documents),
    )

    st.caption("알고리즘 3조 · Python + Streamlit")


# ============================================================
# 5. 자료 관리
# ============================================================

if menu == "📁 자료 관리":

    st.title("📁 학습자료 관리")

    st.write(
        "PDF 및 코드 파일을 등록하고 "
        "과목과 시험일을 설정하세요."
    )

    st.info(
        "현재 업로드한 자료는 Streamlit 세션에 보관됩니다. "
        "서버 또는 세션이 종료되면 자료가 초기화될 수 있습니다."
    )

    # --------------------------------------------------------
    # 파일 업로드
    # --------------------------------------------------------

    with st.form("upload_form"):

        files = st.file_uploader(
            "학습자료 선택",
            type=sorted(
                ext.lstrip(".")
                for ext in SUPPORTED
            ),
            accept_multiple_files=True,
        )

        col1, col2 = st.columns(2)

        with col1:
            subject = st.text_input(
                "과목명",
                value="미지정",
            )

        with col2:
            add_exam = st.checkbox(
                "시험일 설정",
                value=False,
            )

            exam_date = (
                st.date_input(
                    "시험일",
                    value=date.today(),
                )
                if add_exam
                else None
            )

        submit = st.form_submit_button(
            "➕ 자료 등록",
            type="primary",
        )

    # --------------------------------------------------------
    # 파일 등록 처리
    # --------------------------------------------------------

    if submit:

        if not files:
            st.warning("먼저 파일을 선택해 주세요.")

        else:
            added = 0

            for file in files:

                try:
                    content = file.getvalue()

                    # 최대 파일 크기 25MB
                    if len(content) > 25 * 1024 * 1024:
                        st.warning(
                            f"{file.name}: 25MB를 초과하여 "
                            "등록하지 않았습니다."
                        )
                        continue

                    # 기존 PDF/코드 텍스트 추출
                    pages, warning = extract_document(
                        file.name,
                        content,
                    )

                    # 파일 고유 ID 생성
                    doc_id = sha256(
                        file.name.encode("utf-8")
                        + b"\x00"
                        + content
                    ).hexdigest()[:20]

                    # PDF는 원본 파일도 함께 보관
                    pdf_bytes = (
                        content
                        if file.name.lower().endswith(".pdf")
                        else None
                    )

                    st.session_state.documents[doc_id] = {
                        "id": doc_id,
                        "filename": file.name,
                        "subject": subject.strip() or "미지정",
                        "exam_date": exam_date,
                        "pages": pages,
                        "size": len(content),

                        # 새로 추가한 PDF 원본 데이터
                        "pdf_bytes": pdf_bytes,
                    }

                    added += 1

                    if warning:
                        st.warning(
                            f"{file.name}: {warning}"
                        )

                except Exception as exc:
                    st.error(
                        f"{file.name}: 파일을 읽는 중 "
                        f"오류가 발생했습니다. ({exc})"
                    )

            if added > 0:

                # 이전 검색/실험 결과 초기화
                st.session_state.search_result = None
                st.session_state.benchmark_result = None

                st.success(
                    f"{added}개 파일을 등록·갱신했습니다."
                )

    # --------------------------------------------------------
    # 등록 자료 목록
    # --------------------------------------------------------

    st.divider()

    st.subheader("📚 등록된 자료")

    docs = current_documents()

    if not docs:
        st.info("아직 등록된 학습자료가 없습니다.")

    else:
        table_data = []

        for doc in docs:
            table_data.append(
                {
                    "파일명": doc["filename"],
                    "과목": doc["subject"],
                    "시험일": (
                        doc["exam_date"].isoformat()
                        if doc["exam_date"]
                        else "미설정"
                    ),
                    "페이지/단위": len(doc["pages"]),
                    "크기(KB)": round(
                        doc["size"] / 1024,
                        1,
                    ),
                }
            )

        st.dataframe(
            pd.DataFrame(table_data),
            hide_index=True,
            use_container_width=True,
        )

        # ----------------------------------------------------
        # 자료 삭제
        # ----------------------------------------------------

        st.divider()

        st.subheader("자료 삭제")

        labels = {
            doc["id"]: (
                f"{doc['filename']} · {doc['subject']}"
            )
            for doc in docs
        }

        remove_id = st.selectbox(
            "삭제할 자료 선택",
            options=list(labels.keys()),
            format_func=lambda key: labels[key],
        )

        col_delete1, col_delete2 = st.columns(2)

        with col_delete1:

            if st.button(
                "선택한 자료 삭제",
                use_container_width=True,
            ):

                st.session_state.documents.pop(
                    remove_id,
                    None,
                )

                st.session_state.search_result = None
                st.session_state.benchmark_result = None

                st.rerun()

        with col_delete2:

            if st.button(
                "전체 자료 삭제",
                use_container_width=True,
            ):

                st.session_state.documents = {}

                st.session_state.search_result = None
                st.session_state.benchmark_result = None

                st.rerun()


# ============================================================
# 6. 학습자료 검색
# ============================================================

elif menu == "🔍 학습자료 검색":

    st.title("🔍 학습자료 통합 검색")

    st.caption(
        "학습자료에서 검색어를 찾고, "
        "우선순위 점수에 따라 결과를 정렬합니다."
    )

    # --------------------------------------------------------
    # 검색 조건 입력
    # --------------------------------------------------------

    with st.form("search_form"):

        keyword = st.text_input(
            "검색어",
            placeholder="예: 다익스트라, DFS, 정점",
        )

        submitted = st.form_submit_button(
            "🔍 검색하기",
            type="primary",
        )

    # --------------------------------------------------------
    # 검색 실행
    # --------------------------------------------------------

    if submitted:

        if not current_documents():

            st.warning(
                "먼저 '자료 관리'에서 파일을 등록해 주세요."
            )

            st.session_state.search_result = None

        elif not keyword.strip():

            st.warning("검색어를 입력해 주세요.")

            st.session_state.search_result = None

        else:

            # 성능 실험 결과에 따라 검색어에 맞는 알고리즘을 자동으로 고른다
            # (1~2자 또는 반복 검색어 → KMP, 그 외 → Boyer-Moore)
            algorithm, _ = choose_algorithm(keyword.strip())

            ranked, metric = search_and_rank(
                keyword.strip(),
                algorithm,
            )

            st.session_state.search_result = {
                "keyword": keyword.strip(),
                "algorithm": algorithm,
                "ranked": ranked,
                "metric": metric,
            }

    # --------------------------------------------------------
    # 검색 결과 표시
    # --------------------------------------------------------

    found = st.session_state.search_result

    if found:

        st.divider()

        st.subheader(
            f'검색 결과: "{found["keyword"]}"'
        )

        ranked = found["ranked"]
        metric = found["metric"]

        # 검색 성능 요약
        col_a, col_b, col_c = st.columns(3)

        with col_a:
            st.metric(
                "검색된 파일",
                f"{len(ranked)}개",
            )

        with col_b:
            st.metric(
                "탐색 수행시간",
                f'{metric["elapsed_ms"]:.3f} ms',
            )

        with col_c:
            st.metric(
                "문자 비교 횟수",
                f'{metric["comparisons"]:,}회',
            )

        st.caption(
            "탐색 수행시간은 PDF 추출 및 "
            "우선순위 정렬 시간을 제외한 값입니다."
        )

        if not ranked:

            st.info(
                "검색 결과가 없습니다. "
                "다른 검색어를 입력해 보세요."
            )

        # ----------------------------------------------------
        # 개별 검색 결과
        # ----------------------------------------------------

        for index, result in enumerate(
            ranked,
            start=1,
        ):

            st.markdown(
                f"### {index}. 📄 {result['filename']}"
            )

            # 총점
            st.metric(
                "학습 우선순위 점수",
                f"{result['score']:.2f} / 100점",
            )

            st.caption(
                f"과목: {result['subject']} "
                f"| 본문 등장: {result['frequency']}회 "
                f"| 포함 페이지: {len(result['matches'])}개"
            )

            # ------------------------------------------------
            # 개선된 점수 세부 구성
            # ------------------------------------------------

            parts = result["score_parts"]

            with st.expander("📊 우선순위 점수 상세"):

                score_col1, score_col2 = st.columns(2)

                with score_col1:
                    st.metric(
                        "파일명 일치",
                        f'{parts["파일명"]:.2f} / 35',
                    )
                    st.metric(
                        "본문 등장 빈도",
                        f'{parts["본문 빈도"]:.2f} / 25',
                    )

                with score_col2:
                    st.metric(
                        "검색어 포함 페이지",
                        f'{parts["포함 페이지"]:.2f} / 20',
                    )
                    st.metric(
                        "시험 일정",
                        f'{parts["시험"]:.2f} / 20',
                    )

                st.caption(
                    "최종 점수 = 파일명 점수 + "
                    "본문 등장 빈도 점수 + "
                    "검색어 포함 페이지 점수 + "
                    "시험 일정 점수"
                )

            if result["title_match"]:
                st.success("파일명에서 검색어가 발견되었습니다.")

            # ------------------------------------------------
            # PDF 원본 미리보기
            # ------------------------------------------------

            show_search_matches(result)

            st.divider()


# ============================================================
# 7. 알고리즘 성능 비교
# ============================================================

else:

    st.title("📊 문자열 탐색 알고리즘 성능 비교")

    st.write(
        "동일한 검색어와 학습자료를 사용하여 "
        "4가지 문자열 탐색 알고리즘의 성능을 비교합니다."
    )

    st.info(
        "Brute Force / Rabin-Karp / "
        "KMP / Boyer-Moore"
    )

    with st.form("benchmark_form"):

        keyword = st.text_input(
            "비교할 검색어",
            placeholder="예: 알고리즘",
        )

        submit = st.form_submit_button(
            "📊 성능 비교 실행",
            type="primary",
        )

    # --------------------------------------------------------
    # 성능 비교 실행
    # --------------------------------------------------------

    if submit:

        if not current_documents():

            st.warning(
                "먼저 학습자료를 등록해 주세요."
            )

            st.session_state.benchmark_result = None

        elif not keyword.strip():

            st.warning("검색어를 입력해 주세요.")

            st.session_state.benchmark_result = None

        else:

            with st.spinner(
                "알고리즘별 성능을 측정하고 있습니다..."
            ):

                rows, consistent = compare_all(
                    current_documents(),
                    keyword.strip(),
                    repeats=5,
                )

            st.session_state.benchmark_result = {
                "keyword": keyword.strip(),
                "rows": rows,
                "consistent": consistent,
            }

    # --------------------------------------------------------
    # 비교 결과 출력
    # --------------------------------------------------------

    benchmark = st.session_state.benchmark_result

    if benchmark:

        st.divider()

        st.subheader(
            f'검색어: "{benchmark["keyword"]}"'
        )

        # 정확성 확인
        if benchmark["consistent"]:

            st.success(
                "정확성 검증 통과: "
                "네 알고리즘이 동일한 검색 위치를 찾았습니다."
            )

        else:

            st.error(
                "정확성 검증 실패: "
                "알고리즘별 검색 결과가 일치하지 않습니다."
            )

        df = pd.DataFrame(
            benchmark["rows"]
        )

        st.dataframe(
            df,
            hide_index=True,
            use_container_width=True,
        )

        # ----------------------------------------------------
        # 비교 그래프
        # ----------------------------------------------------

        col1, col2 = st.columns(2)

        with col1:

            st.markdown("#### 실행시간 비교 (ms)")

            st.bar_chart(
                df.set_index("알고리즘")[
                    "시간(ms)"
                ]
            )

        with col2:

            st.markdown("#### 문자 비교 횟수")

            st.bar_chart(
                df.set_index("알고리즘")[
                    "문자 비교 횟수"
                ]
            )

        st.caption(
            "실행시간은 5회 측정값의 중앙값입니다. "
            "비교 횟수는 전처리(KMP의 LPS, Boyer-Moore의 good-suffix 표) 비교를 포함하며, "
            "Rabin-Karp는 창마다 해시값 비교 1회와 해시 일치 후 "
            "문자 검증 횟수를 합산합니다."
        )

        # ----------------------------------------------------
        # CSV 다운로드
        # ----------------------------------------------------

        st.download_button(
            "⬇️ 성능 비교 결과 CSV 다운로드",
            data=df.to_csv(
                index=False,
            ).encode("utf-8-sig"),
            file_name="studyfinder_benchmark.csv",
            mime="text/csv",
        )
