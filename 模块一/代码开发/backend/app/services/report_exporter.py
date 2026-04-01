from __future__ import annotations

import io
import re

from docx import Document
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfgen import canvas


def export_report_content(markdown: str, format: str) -> tuple[bytes, str, str]:
    if format == "md":
        return markdown.encode("utf-8"), "text/markdown; charset=utf-8", "md"
    if format == "txt":
        text = _markdown_to_plain_text(markdown)
        return text.encode("utf-8"), "text/plain; charset=utf-8", "txt"
    if format == "docx":
        return _build_docx(markdown), (
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        ), "docx"
    if format == "pdf":
        return _build_pdf(markdown), "application/pdf", "pdf"
    raise ValueError("Unsupported export format")


def _markdown_to_plain_text(markdown: str) -> str:
    text = re.sub(r"^#+\s*", "", markdown, flags=re.MULTILINE)
    text = re.sub(r"^\-\s*", "• ", text, flags=re.MULTILINE)
    return text.strip()


def _build_docx(markdown: str) -> bytes:
    document = Document()
    for raw_line in markdown.splitlines():
        line = raw_line.rstrip()
        if not line:
            document.add_paragraph("")
            continue
        if line.startswith("# "):
            document.add_heading(line[2:].strip(), level=1)
        elif line.startswith("## "):
            document.add_heading(line[3:].strip(), level=2)
        elif line.startswith("### "):
            document.add_heading(line[4:].strip(), level=3)
        elif line.startswith("- "):
            document.add_paragraph(line[2:].strip(), style="List Bullet")
        else:
            document.add_paragraph(line)

    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def _build_pdf(markdown: str) -> bytes:
    buffer = io.BytesIO()
    pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
    pdf = canvas.Canvas(buffer, pagesize=A4)
    pdf.setTitle("专利性分析报告")
    pdf.setFont("STSong-Light", 12)

    width, height = A4
    left_margin = 20 * mm
    top_margin = 20 * mm
    line_height = 7 * mm
    y = height - top_margin

    lines = []
    for raw_line in markdown.splitlines():
      line = _markdown_to_plain_text(raw_line)
      if not line:
          lines.append("")
      else:
          lines.extend(_wrap_text(line, 42))

    for line in lines:
        if y < 20 * mm:
            pdf.showPage()
            pdf.setFont("STSong-Light", 12)
            y = height - top_margin
        pdf.drawString(left_margin, y, line)
        y -= line_height

    pdf.save()
    return buffer.getvalue()


def _wrap_text(text: str, width: int) -> list[str]:
    if len(text) <= width:
        return [text]
    return [text[i : i + width] for i in range(0, len(text), width)]
