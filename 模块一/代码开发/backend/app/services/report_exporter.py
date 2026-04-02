from __future__ import annotations

import io
import re

from docx import Document
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfgen import canvas


def export_report_content(report: dict, format: str) -> tuple[bytes, str, str]:
    excel_tsv = report.get("excel_tsv", "")
    if format == "xls":
        return _build_excel_html(excel_tsv), "application/vnd.ms-excel; charset=utf-8", "xls"
    raise ValueError("Unsupported export format")


def _escape_html(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def _build_excel_html(tsv: str) -> bytes:
    rows = [line.split("\t") for line in tsv.splitlines() if line.strip()]
    if not rows:
        rows = [["文件类型", "专利名称", "IPC分类号", "核心技术领域", "要解决的技术问题", "核心技术方案（关键特征）", "核心创新点关键词", "技术效果关键词", "补充说明"]]

    header = rows[0]
    body = rows[1:]
    col_widths = ["110", "260", "140", "240", "260", "340", "220", "220", "220"]
    html_parts = [
        "<html xmlns:o=\"urn:schemas-microsoft-com:office:office\" xmlns:x=\"urn:schemas-microsoft-com:office:excel\">",
        "<head><meta charset=\"utf-8\">",
        "<meta http-equiv=\"Content-Type\" content=\"text/html; charset=utf-8\">",
        "<style>",
        "body{margin:0;padding:12px;background:#ffffff;}",
        "table{border-collapse:collapse;table-layout:fixed;font-family:'Microsoft YaHei',sans-serif;font-size:11pt;width:2010px;}",
        "th,td{border:1px solid #999;padding:8px;vertical-align:top;word-break:break-word;white-space:pre-wrap;line-height:1.5;}",
        "th{background:#eaf2ff;font-weight:700;text-align:center;}",
        "tr:nth-child(even) td{background:#fafafa;}",
        ".source-row td{background:#fff7e8;font-weight:600;}",
        ".narrow{font-size:10.5pt;}",
        "</style>",
        "<!--[if gte mso 9]><xml><x:ExcelWorkbook><x:ExcelWorksheets><x:ExcelWorksheet><x:Name>专利对比表</x:Name><x:WorksheetOptions><x:DisplayGridlines/></x:WorksheetOptions></x:ExcelWorksheet></x:ExcelWorksheets></x:ExcelWorkbook></xml><![endif]-->",
        "</head><body><table><colgroup>",
    ]
    html_parts.extend(f"<col style=\"width:{width}px\">" for width in col_widths[: len(header)])
    html_parts.append("</colgroup><thead><tr>")
    html_parts.extend(f"<th>{_escape_html(cell)}</th>" for cell in header)
    html_parts.append("</tr></thead><tbody>")
    for row_index, row in enumerate(body, start=1):
        padded_row = row + [""] * (len(header) - len(row))
        row_class = " class=\"source-row\"" if row_index == 1 else ""
        html_parts.append(f"<tr{row_class}>")
        for col_index, cell in enumerate(padded_row[: len(header)]):
            cell_class = " class=\"narrow\"" if col_index in {2, 6, 7} else ""
            html_parts.append(f"<td{cell_class}>{_escape_html(cell)}</td>")
        html_parts.append("</tr>")
    html_parts.append("</tbody></table></body></html>")
    return "".join(html_parts).encode("utf-8")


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
