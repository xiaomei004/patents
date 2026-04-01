from __future__ import annotations

import io
import re
import zipfile
from pathlib import Path

from pdfminer.high_level import extract_text


def extract_document_text(file_name: str, content: bytes) -> tuple[str, str]:
    suffix = Path(file_name).suffix.lower()

    if suffix in {".txt", ".md"}:
        return _decode_text(content), suffix.lstrip(".")

    if suffix == ".docx":
        return _extract_docx_text(content), "docx"

    if suffix == ".pdf":
        return _extract_pdf_text(content), "pdf"

    return _decode_text(content), suffix.lstrip(".") or "unknown"


def _decode_text(content: bytes) -> str:
    for encoding in ("utf-8", "utf-8-sig", "gbk", "gb18030"):
        try:
            return content.decode(encoding)
        except UnicodeDecodeError:
            continue
    return content.decode("utf-8", errors="ignore")


def _extract_docx_text(content: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        data = archive.read("word/document.xml").decode("utf-8", "ignore")
    text = re.sub(r"<w:tab[^>]*/>", "\t", data)
    text = re.sub(r"</w:p>", "\n", text)
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"\n\s*\n+", "\n", text)
    return text.strip()


def _extract_pdf_text(content: bytes) -> str:
    return extract_text(io.BytesIO(content)).strip()
