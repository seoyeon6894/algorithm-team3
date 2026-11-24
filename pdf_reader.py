"""문서별 텍스트 전처리. PDF는 텍스트 기반 PDF에 한해 지원."""
from io import BytesIO
from pathlib import Path
import pymupdf

SUPPORTED = {".pdf", ".txt", ".py", ".c", ".cpp", ".h", ".hpp", ".md"}


def extract_document(filename: str, content: bytes) -> tuple[list[dict], str | None]:
    """(페이지 또는 파일 단위 텍스트 목록, 경고 메시지) 반환."""
    suffix = Path(filename).suffix.lower()
    if suffix not in SUPPORTED:
        raise ValueError(f"지원하지 않는 형식: {suffix}")
    if suffix == ".pdf":
        pages = []
        with pymupdf.open(stream=content, filetype="pdf") as pdf:
            if pdf.needs_pass:
                raise ValueError("암호화된 PDF는 지원하지 않습니다.")
            for page_number, page in enumerate(pdf, start=1):
                pages.append({"page": page_number, "text": page.get_text("text")})
        warning = None
        if not any(p["text"].strip() for p in pages):
            warning = "텍스트를 추출하지 못했습니다. 스캔 PDF는 OCR이 필요할 수 있습니다."
        return pages, warning

    for encoding in ("utf-8-sig", "cp949"):
        try:
            text = content.decode(encoding)
            return [{"page": None, "text": text}], None
        except UnicodeDecodeError:
            pass
    return [{"page": None, "text": content.decode("utf-8", errors="replace")}], "일부 문자가 깨졌을 수 있습니다."
