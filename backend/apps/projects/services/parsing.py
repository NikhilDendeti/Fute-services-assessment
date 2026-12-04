"""File validation, text extraction and rule-based 'Key: value' fact extraction."""
import io
import re

from apps.api.errors import ServiceError

ALLOWED_EXTENSIONS = {".txt": "text/plain", ".pdf": "application/pdf"}
MIN_TEXT_CHARS = 10


def extract_text(uploaded_file, max_kb):
    """Return (text, mime_type, size_bytes) or raise ServiceError(422)."""
    name = (getattr(uploaded_file, "name", "") or "").lower()
    ext = "." + name.rsplit(".", 1)[-1] if "." in name else ""
    if ext not in ALLOWED_EXTENSIONS:
        raise ServiceError("invalid_file_type", "Only .txt and text-based .pdf files are accepted.", 422)

    data = uploaded_file.read()
    if len(data) == 0:
        raise ServiceError("empty_file", "The uploaded file is empty.", 422)
    if len(data) > max_kb * 1024:
        raise ServiceError("file_too_large", f"File exceeds the {max_kb} KB limit.", 422)

    if ext == ".txt":
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise ServiceError("invalid_encoding", "Text files must be UTF-8 encoded.", 422)
    else:
        text = _pdf_text(data)

    text = text.replace("\x00", "").strip()
    if len(text) < MIN_TEXT_CHARS:
        raise ServiceError(
            "no_text_content",
            "No readable text found (scanned or image-only PDFs are not supported).",
            422,
        )
    return text, ALLOWED_EXTENSIONS[ext], len(data)


def _pdf_text(data):
    from pypdf import PdfReader
    from pypdf.errors import PyPdfError

    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            raise ServiceError("encrypted_pdf", "Encrypted PDFs are not supported.", 422)
        return "\n".join((page.extract_text() or "") for page in reader.pages)
    except ServiceError:
        raise
    except (PyPdfError, ValueError, KeyError, OSError):
        raise ServiceError("invalid_pdf", "The PDF could not be read.", 422)


def slugify_key(label):
    return re.sub(r"[^a-z0-9]+", "_", label.casefold()).strip("_")[:100]


_SEGMENT_SPLIT = re.compile(r"\.\s+|\n+")
_FACT = re.compile(r"^([^:]{1,80}):\s*(.+)$")


def extract_facts(text):
    """Parse 'Label: value.' segments. Returns list of (key, label, value); first occurrence wins."""
    facts, seen = [], set()
    for segment in _SEGMENT_SPLIT.split(text):
        segment = segment.strip().rstrip(".").strip()
        match = _FACT.match(segment)
        if not match:
            continue
        label, value = match.group(1).strip(), match.group(2).strip()
        key = slugify_key(label)
        if key and key not in seen and value:
            seen.add(key)
            facts.append((key, label, value[:500]))
    return facts
