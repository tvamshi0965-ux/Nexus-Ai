import io
import re
from datetime import datetime


def _clean_markdown(text: str) -> str:
    text = re.sub(r"^#{1,6}\s*", "", text, flags=re.MULTILINE)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = text.replace("**", "").replace("`", "")
    return text


def _pdf_text(text: str) -> str:
    return (text or "").encode("latin-1", "ignore").decode("latin-1")


def markdown_report(title: str, report: str, sources: list[dict]) -> bytes:
    lines = [f"# {title}", "", f"_Generated: {datetime.utcnow().isoformat(timespec='seconds')}Z_", "", report.strip(), "", "## Sources", ""]
    for index, source in enumerate(sources, start=1):
        date = f" · {source.get('published_date')}" if source.get("published_date") else ""
        fetched = "" if source.get("fetched") else " · snippet"
        lines.append(f"{index}. [{source.get('title') or source.get('url')}]({source.get('url')}){date}{fetched}")
    return "\n".join(lines).encode("utf-8")


def html_report(title: str, report: str, sources: list[dict]) -> bytes:
    import html as html_lib

    safe_title = html_lib.escape(title)
    safe_report = html_lib.escape(report).replace("\n", "<br>")
    source_items = "".join(
        f"<li><a href='{html_lib.escape(str(source.get('url')))}'>{html_lib.escape(source.get('title') or source.get('url'))}</a>"
        + (f" <small>{html_lib.escape(str(source.get('published_date')))}</small>" if source.get("published_date") else "")
        + "</li>"
        for source in sources
    )
    doc = f"""<!doctype html><html><head><meta charset='utf-8'><title>{safe_title}</title>
<style>body{{font-family:Segoe UI,Arial,sans-serif;max-width:900px;margin:40px auto;padding:0 24px;color:#111}}h1{{font-size:28px}}a{{color:#0b5fff}}li{{margin:6px 0}}small{{color:#666}}</style></head>
<body><h1>{safe_title}</h1><p><em>Generated {datetime.utcnow().isoformat(timespec='seconds')}Z</em></p><div>{safe_report}</div><h2>Sources</h2><ol>{source_items}</ol></body></html>"""
    return doc.encode("utf-8")


def pdf_report(title: str, report: str, sources: list[dict]) -> bytes:
    from fpdf import FPDF

    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    pdf.set_font("helvetica", "B", 16)
    pdf.multi_cell(0, 10, _pdf_text(_clean_markdown(title))[:180], new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("helvetica", "", 10)
    pdf.cell(0, 8, f"Generated {datetime.utcnow().isoformat(timespec='seconds')}Z", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)
    for raw in (report or "").splitlines():
        line = _clean_markdown(raw).strip()
        if not line:
            pdf.ln(2)
            continue
        try:
            pdf.multi_cell(0, 5, _pdf_text(line), new_x="LMARGIN", new_y="NEXT")
        except Exception:
            continue
    pdf.add_page()
    pdf.set_font("helvetica", "B", 14)
    pdf.cell(0, 10, "Sources", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("helvetica", "", 10)
    for index, source in enumerate(sources, start=1):
        label = _clean_markdown(source.get("title") or source.get("url"))[:120]
        date = f" ({source.get('published_date')})" if source.get("published_date") else ""
        pdf.multi_cell(0, 6, _pdf_text(f"{index}. {label} - {source.get('url')}{date}"), new_x="LMARGIN", new_y="NEXT")
    return bytes(pdf.output())


def docx_report(title: str, report: str, sources: list[dict]) -> bytes:
    import docx

    document = docx.Document()
    document.add_heading(title, level=1)
    document.add_paragraph(f"Generated {datetime.utcnow().isoformat(timespec='seconds')}Z")
    for raw in (report or "").splitlines():
        line = _clean_markdown(raw).strip()
        if not line:
            continue
        if line.startswith("#"):
            document.add_heading(line.lstrip("#").strip(), level=2)
        else:
            document.add_paragraph(line)
    document.add_heading("Sources", level=2)
    for index, source in enumerate(sources, start=1):
        label = source.get("title") or source.get("url")
        date = f" · {source.get('published_date')}" if source.get("published_date") else ""
        paragraph = document.add_paragraph(f"{index}. {label}{date}")
        if source.get("url"):
            paragraph.add_run(f" — {source.get('url')}")
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def export_report(title: str, report: str, sources: list[dict], fmt: str) -> tuple[bytes, str, str]:
    fmt = fmt.lower()
    safe_title = re.sub(r"[^A-Za-z0-9_.-]+", "_", title)[:80] or "research_report"
    if fmt == "md":
        return markdown_report(title, report, sources), "text/markdown", f"{safe_title}.md"
    if fmt == "html":
        return html_report(title, report, sources), "text/html", f"{safe_title}.html"
    if fmt == "pdf":
        return pdf_report(title, report, sources), "application/pdf", f"{safe_title}.pdf"
    if fmt == "docx":
        return docx_report(title, report, sources), "application/vnd.openxmlformats-officedocument.wordprocessingml.document", f"{safe_title}.docx"
    raise ValueError("Unsupported export format")
