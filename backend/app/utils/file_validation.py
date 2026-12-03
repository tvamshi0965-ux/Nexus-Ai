from fastapi import UploadFile

from ..config import settings

PDF_MIME_TYPES = {"application/pdf", "application/x-pdf", ""}


def validate_pdf_upload(file: UploadFile) -> str | None:
    filename = file.filename or ""
    if not filename.lower().endswith(".pdf"):
        return "Only PDF files are supported"

    content_type = (file.content_type or "").lower()
    if content_type and content_type not in PDF_MIME_TYPES:
        return "Uploaded file must be a PDF"

    max_bytes = settings.max_upload_mb * 1024 * 1024
    if file.size is not None and file.size > max_bytes:
        return f"File exceeds the {settings.max_upload_mb}MB limit"

    try:
        header = file.file.read(5)
        file.file.seek(0)
    except Exception:
        return "Could not read uploaded file"

    if header != b"%PDF-":
        return "File is not a valid PDF"
    return None


AVATAR_MAX_BYTES = 2 * 1024 * 1024
AVATAR_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


def validate_avatar_upload(file: UploadFile) -> str | None:
    filename = file.filename or ""
    ext = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in AVATAR_EXTENSIONS:
        return "Avatar must be a JPG, PNG, or WebP image"

    content_type = (file.content_type or "").lower()
    if content_type and not content_type.startswith("image/"):
        return "Avatar must be an image"

    if file.size is not None and file.size > AVATAR_MAX_BYTES:
        return "Avatar exceeds the 2MB limit"

    try:
        header = file.file.read(16)
        file.file.seek(0)
    except Exception:
        return "Could not read uploaded file"

    if ext == ".png" and not header.startswith(b"\x89PNG"):
        return "File is not a valid PNG image"
    if ext in {".jpg", ".jpeg"} and not header.startswith(b"\xff\xd8"):
        return "File is not a valid JPEG image"
    if ext == ".webp" and header[0:4] != b"RIFF" or ext == ".webp" and header[8:12] != b"WEBP":
        return "File is not a valid WebP image"
    return None
