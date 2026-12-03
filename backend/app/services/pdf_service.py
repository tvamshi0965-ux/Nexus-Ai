import fitz


def _clean_text(text: str) -> str:
    lines = [line.strip() for line in text.replace("\r", "\n").split("\n")]
    cleaned = "\n".join(line for line in lines if line)
    return "\n\n".join(part.strip() for part in cleaned.split("\n\n") if part.strip())


def extract_pdf(file_bytes: bytes) -> dict:
    try:
        doc = fitz.open(stream=file_bytes, filetype="pdf")
    except Exception as exc:
        raise ValueError("Could not open PDF file") from exc

    pages = []
    try:
        total_pages = doc.page_count
        for index in range(total_pages):
            page = doc.load_page(index)
            text = _clean_text(page.get_text("text") or "")
            if text:
                pages.append({"page_number": index + 1, "text": text})
    finally:
        doc.close()

    if not pages:
        raise ValueError("PDF contains no extractable text")
    return {"pages": pages, "total_pages": total_pages}
