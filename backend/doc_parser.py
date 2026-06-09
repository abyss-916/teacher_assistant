"""文档解析层：txt / docx / pdf → 纯文本。

依赖（见 requirements.txt）：python-docx、pdfplumber。
缺失依赖时给出清晰错误，不让整个服务崩溃。
"""
import io

import vision


def parse(filename: str, raw: bytes) -> str:
    name = (filename or "").lower()
    if name.endswith(".txt") or name.endswith(".md"):
        return _decode_text(raw)
    if name.endswith(".docx"):
        return _parse_docx(raw)
    if name.endswith(".pdf"):
        return _parse_pdf(raw)
    if vision.is_image(name):
        # 图片 → GLM-4V-Flash 识别文字（读图）
        return vision.image_to_text(filename, raw)
    # 兜底：当作纯文本
    return _decode_text(raw)


def _decode_text(raw: bytes) -> str:
    for enc in ("utf-8", "gb18030", "utf-16", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="ignore")


def _parse_docx(raw: bytes) -> str:
    try:
        from docx import Document  # type: ignore
    except ImportError:
        raise RuntimeError("缺少 python-docx，请先 pip install python-docx")
    doc = Document(io.BytesIO(raw))
    return "\n".join(p.text for p in doc.paragraphs)


def _parse_pdf(raw: bytes) -> str:
    try:
        import pdfplumber  # type: ignore
    except ImportError:
        raise RuntimeError("缺少 pdfplumber，请先 pip install pdfplumber")
    parts = []
    with pdfplumber.open(io.BytesIO(raw)) as pdf:
        for page in pdf.pages:
            parts.append(page.extract_text() or "")
    return "\n".join(parts)
