import re
from dataclasses import dataclass, field
from hashlib import sha256
from pathlib import Path
from threading import Lock
from typing import BinaryIO
from uuid import uuid4

import pymupdf

from app.core.errors import AppError
from app.library.schemas import DOI_RE

# PyMuPDF operations are serialized within each worker.
_pdf_lock = Lock()
MAX_EXTRACTED_CHARACTERS = 2_000_000
PARSER_VERSION = "pymupdf-page-v1"
_STORAGE_KEY = re.compile(r"[0-9a-f]{32}\.pdf")


@dataclass
class ParsedPDF:
    page_count: int
    title: str
    authors: str | None = None
    abstract: str | None = None
    doi: str | None = None
    publication_year: int | None = None
    page_text: list[tuple[int, str]] = field(default_factory=list)
    error: str | None = None

    @property
    def status(self) -> str:
        if self.error:
            return "failed"
        return "ready" if self.page_text else "no_text"


def pdf_path(data_dir: Path, storage_key: str) -> Path:
    root = data_dir.resolve() / "pdfs"
    if not _STORAGE_KEY.fullmatch(storage_key):
        raise AppError(404, "pdf_not_found", "PDF not found.")
    path = root / storage_key
    if root.resolve() != root or path.resolve() != path:
        raise AppError(404, "pdf_not_found", "PDF not found.")
    return path


def save_pdf(data_dir: Path, source: BinaryIO, max_bytes: int) -> tuple[Path, str]:
    source.seek(0)
    header = source.read(min(1024, max_bytes + 1))
    if len(header) > max_bytes:
        raise AppError(413, "pdf_too_large", "PDF exceeds the upload size limit.")
    if not re.search(rb"%PDF-\d\.\d", header):
        raise AppError(415, "invalid_pdf", "Upload a valid PDF document.")

    path = pdf_path(data_dir, f"{uuid4().hex}.pdf")
    path.parent.mkdir(parents=True, exist_ok=True)
    digest = sha256()
    size = 0
    source.seek(0)
    with path.open("xb") as target:
        try:
            while chunk := source.read(128 * 1024):
                size += len(chunk)
                if size > max_bytes:
                    raise AppError(413, "pdf_too_large", "PDF exceeds the upload size limit.")
                digest.update(chunk)
                target.write(chunk)
        except BaseException:
            target.close()
            path.unlink(missing_ok=True)
            raise
    return path, digest.hexdigest()


def apply_metadata(parsed: ParsedPDF, metadata: dict, first_pages: str) -> None:
    title = (metadata.get("title") or "").strip()
    if title:
        parsed.title = title[:512]
    author_line = re.search(r"(?im)^authors?\s*:\s*([^\n]+)", first_pages)
    authors = (metadata.get("author") or (author_line[1] if author_line else "")).strip()
    parsed.authors = authors[:2048] or None
    abstract = re.search(
        r"^\s*abstract\b[:.\s–—]*(.+?)(?=\n\s*(?:keywords|index terms|(?:1\.?\s*)?introduction)"
        r"\b|\Z)",
        first_pages,
        re.IGNORECASE | re.MULTILINE | re.DOTALL,
    )
    if abstract:
        parsed.abstract = " ".join(abstract[1].split())[:12000] or None
    doi = DOI_RE.search(" ".join([metadata.get("subject") or "", first_pages]))
    if doi:
        parsed.doi = doi[0].rstrip(".,;:)]}").casefold()[:255]
    year = re.search(
        r"\b(?:copyright|©|published\s+(?:in\s+)?)\s*((?:19|20)\d{2})\b", first_pages, re.IGNORECASE
    )
    if not year:
        year = re.match(r"(?:D:)?((?:19|20)\d{2})", metadata.get("creationDate") or "")
    if year:
        parsed.publication_year = int(year[1])


def parse_pdf(path: Path, fallback_title: str, max_pages: int) -> ParsedPDF:
    with _pdf_lock:
        try:
            document = pymupdf.open(stream=path.read_bytes(), filetype="pdf")
        except (pymupdf.FileDataError, RuntimeError, ValueError):
            raise AppError(415, "invalid_pdf", "Upload a valid PDF document.") from None
        with document:
            if document.needs_pass:
                raise AppError(422, "encrypted_pdf", "Password-protected PDFs are not supported.")
            if not document.is_pdf or document.page_count == 0:
                raise AppError(415, "invalid_pdf", "Upload a valid PDF document.")
            if document.page_count > max_pages:
                raise AppError(422, "pdf_page_limit", "PDF exceeds the page limit.")

            parsed = ParsedPDF(document.page_count, fallback_title)
            characters = 0
            try:
                for page in document:
                    text = page.get_text(sort=True).strip()
                    characters += len(text)
                    if characters > MAX_EXTRACTED_CHARACTERS:
                        parsed.error = "text_limit"
                        parsed.page_text.clear()
                        return parsed
                    if text:
                        parsed.page_text.append((page.number + 1, text))
                first_pages = "\n".join(text for page, text in parsed.page_text if page <= 2)
                apply_metadata(parsed, document.metadata or {}, first_pages)
            except (RuntimeError, ValueError, OSError):
                parsed.page_text.clear()
                parsed.error = "text_extraction_failed"
            return parsed
