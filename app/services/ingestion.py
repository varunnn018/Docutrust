import re
import uuid
from pathlib import Path

from app.config import UPLOAD_DIR, get_settings
from app.models import Chunk, DocumentMeta
from app.services.embeddings import embeddings
from app.services.text import normalize_text, summarize_terms


def extract_pdf_pages(path: Path) -> list[str]:
    try:
        from pypdf import PdfReader
    except Exception as exc:
        raise RuntimeError("PDF parsing requires the pypdf package. Install requirements.txt first.") from exc

    reader = PdfReader(str(path))
    pages: list[str] = []
    for page in reader.pages:
        pages.append(normalize_text(page.extract_text() or ""))
    return pages


def split_structural_chunks(text: str, max_chars: int = 1100) -> list[tuple[str, str]]:
    headings = re.split(r"(?=(?:\n|^)(?:[A-Z][A-Z0-9 &/,-]{5,}|[0-9]+(?:\.[0-9]+)*\s+[A-Z][^\n]{4,}))", text)
    chunks: list[tuple[str, str]] = []
    for block in headings or [text]:
        clean = normalize_text(block)
        if not clean:
            continue
        section = clean[:80]
        while len(clean) > max_chars:
            boundary = clean.rfind(". ", 0, max_chars)
            boundary = boundary if boundary > 350 else max_chars
            part = clean[:boundary].strip()
            chunks.append((section, part))
            clean = clean[boundary:].strip()
        if clean:
            chunks.append((section, clean))
    return chunks


def ingest_pdf(file_bytes: bytes, filename: str) -> tuple[DocumentMeta, list[Chunk], Path]:
    settings = get_settings()
    document_id = uuid.uuid4().hex[:12]
    safe_name = re.sub(r"[^a-zA-Z0-9_.-]+", "_", filename).strip("_") or "document.pdf"
    path = UPLOAD_DIR / f"{document_id}_{safe_name}"
    path.write_bytes(file_bytes)

    pages = extract_pdf_pages(path)
    chunks: list[Chunk] = []
    for index, page_text in enumerate(pages, start=1):
        for section, text in split_structural_chunks(page_text):
            if len(text) < 40:
                continue
            chunk_id = f"{document_id}-p{index}-{len(chunks) + 1}"
            chunks.append(
                Chunk(
                    chunk_id=chunk_id,
                    document_id=document_id,
                    filename=filename,
                    page=index,
                    section=section,
                    text=text,
                    terms=summarize_terms(text),
                    embedding=embeddings.embed(text),
                )
            )

    meta = DocumentMeta(
        document_id=document_id,
        filename=filename,
        client_id=settings.client_id,
        pages=len(pages),
        chunks=len(chunks),
    )
    return meta, chunks, path
