"""Document ingestion and lexical retrieval for the approved knowledge base."""

from __future__ import annotations

import hashlib
import io
import re
import zipfile
from dataclasses import dataclass
from pathlib import PurePath

from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from docx import Document as WordDocument
from pypdf import PdfReader

from .models import KnowledgeChunk, KnowledgeDocument

MAX_UPLOAD_BYTES = 2 * 1024 * 1024
MAX_EXTRACTED_CHARS = 500_000
MAX_CHUNK_CHARS = 1_800
_HEADING = re.compile(r"^#{1,6}\s+(.+?)\s*#*\s*$")
_WORD = re.compile(r"[\w-]+", re.UNICODE)


class KnowledgeIngestionError(ValueError):
    """An uploaded knowledge source could not be safely converted to text."""


@dataclass(frozen=True)
class ExtractedSection:
    heading: str
    text: str
    page_number: int | None = None


def _clean_text(text: str) -> str:
    text = text.replace("\x00", " ").replace("\r\n", "\n").replace("\r", "\n")
    return "\n".join(line.strip() for line in text.splitlines()).strip()


def _text_sections(text: str) -> list[ExtractedSection]:
    heading = ""
    current: list[str] = []
    sections: list[ExtractedSection] = []
    for line in text.splitlines():
        match = _HEADING.match(line.strip())
        if match:
            if current:
                sections.append(ExtractedSection(heading, "\n".join(current)))
                current = []
            heading = match.group(1)[:255]
        elif line.strip():
            current.append(line.strip())
    if current:
        sections.append(ExtractedSection(heading, "\n".join(current)))
    return sections


def _extract_pdf(data: bytes) -> list[ExtractedSection]:
    if not data.startswith(b"%PDF-"):
        raise KnowledgeIngestionError("The selected file is not a valid PDF.")
    try:
        reader = PdfReader(io.BytesIO(data), strict=False)
        if reader.is_encrypted:
            raise KnowledgeIngestionError("Password-protected PDFs are not supported.")
        if len(reader.pages) > 500:
            raise KnowledgeIngestionError("PDFs are limited to 500 pages.")
        sections = []
        size = 0
        for page_number, page in enumerate(reader.pages, start=1):
            page_text = _clean_text(page.extract_text() or "")
            size += len(page_text)
            if size > MAX_EXTRACTED_CHARS:
                raise KnowledgeIngestionError(
                    "Extracted document text exceeds the 500,000 character limit."
                )
            if page_text:
                sections.append(ExtractedSection("", page_text, page_number))
        return sections
    except KnowledgeIngestionError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise KnowledgeIngestionError("The PDF could not be read. Try exporting it again.") from exc


def _extract_docx(data: bytes) -> list[ExtractedSection]:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            infos = archive.infolist()
            if len(infos) > 1_000 or sum(item.file_size for item in infos) > 20_000_000:
                raise KnowledgeIngestionError("The Word document expands beyond the allowed size.")
            if "word/document.xml" not in archive.namelist():
                raise KnowledgeIngestionError("The selected file is not a valid Word document.")
        document = WordDocument(io.BytesIO(data))
        sections: list[ExtractedSection] = []
        heading = ""
        paragraphs: list[str] = []
        size = 0
        for paragraph in document.paragraphs:
            text = _clean_text(paragraph.text)
            if not text:
                continue
            size += len(text)
            if size > MAX_EXTRACTED_CHARS:
                raise KnowledgeIngestionError(
                    "Extracted document text exceeds the 500,000 character limit."
                )
            if paragraph.style and paragraph.style.name.startswith("Heading"):
                if paragraphs:
                    sections.append(ExtractedSection(heading, "\n".join(paragraphs)))
                    paragraphs = []
                heading = text[:255]
            else:
                paragraphs.append(text)
        for table in document.tables:
            for row in table.rows:
                row_text = " | ".join(_clean_text(cell.text) for cell in row.cells)
                if row_text.strip(" |"):
                    paragraphs.append(row_text)
                    size += len(row_text)
                    if size > MAX_EXTRACTED_CHARS:
                        raise KnowledgeIngestionError(
                            "Extracted document text exceeds the 500,000 character limit."
                        )
        if paragraphs:
            sections.append(ExtractedSection(heading, "\n".join(paragraphs)))
        return sections
    except KnowledgeIngestionError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise KnowledgeIngestionError("The Word document could not be read.") from exc


def extract_upload(upload) -> tuple[str, str, str, list[ExtractedSection]]:
    """Return sanitized filename, type, SHA-256 of the bytes, and text sections."""
    if upload.size > MAX_UPLOAD_BYTES:
        raise KnowledgeIngestionError("Uploads are limited to 2 MB.")
    filename = PurePath(upload.name.replace("\\", "/")).name[:255]
    suffix = PurePath(filename).suffix.lower()
    if suffix not in {".txt", ".md", ".pdf", ".docx"}:
        raise KnowledgeIngestionError("Choose a PDF, Word document, Markdown, or text file.")
    data = upload.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise KnowledgeIngestionError("Uploads are limited to 2 MB.")
    digest = hashlib.sha256(data).hexdigest()
    if suffix == ".pdf":
        file_type, sections = "pdf", _extract_pdf(data)
    elif suffix == ".docx":
        file_type, sections = "docx", _extract_docx(data)
    else:
        try:
            text = _clean_text(data.decode("utf-8-sig"))
        except UnicodeDecodeError as exc:
            raise KnowledgeIngestionError(
                "Text and Markdown files must use UTF-8 encoding."
            ) from exc
        if len(text) > MAX_EXTRACTED_CHARS:
            raise KnowledgeIngestionError(
                "Extracted document text exceeds the 500,000 character limit."
            )
        file_type = suffix[1:]
        sections = _text_sections(text)
        if not sections and text:
            sections = [ExtractedSection("", text)]
    if not sections:
        raise KnowledgeIngestionError(
            "No searchable text was found. Scanned image-only PDFs are not supported."
        )
    return filename, file_type, digest, sections


def sections_from_text(text: str) -> tuple[str, list[ExtractedSection]]:
    normalized = _clean_text(text)
    if not normalized:
        raise KnowledgeIngestionError("Paste text or upload a document.")
    if len(normalized) > MAX_EXTRACTED_CHARS:
        raise KnowledgeIngestionError("Knowledge text is limited to 500,000 characters.")
    sections = _text_sections(normalized) or [ExtractedSection("", normalized)]
    digest = hashlib.sha256(normalized.encode("utf-8")).hexdigest()
    return digest, sections


def _split_long_text(text: str) -> list[str]:
    pieces = []
    remaining = text.strip()
    while len(remaining) > MAX_CHUNK_CHARS:
        cut = remaining.rfind(" ", 0, MAX_CHUNK_CHARS)
        cut = cut if cut > 0 else MAX_CHUNK_CHARS
        pieces.append(remaining[:cut].strip())
        remaining = remaining[max(0, cut - 180) :].strip()
    if remaining:
        pieces.append(remaining)
    return pieces


def make_chunks(sections: list[ExtractedSection]) -> list[dict]:
    rows: list[dict] = []
    for section in sections:
        buffer = ""
        for paragraph in section.text.splitlines():
            paragraph = paragraph.strip()
            if not paragraph:
                continue
            for piece in _split_long_text(paragraph):
                combined = f"{buffer}\n{piece}".strip() if buffer else piece
                if len(combined) > MAX_CHUNK_CHARS and buffer:
                    rows.append(
                        {
                            "sequence": len(rows) + 1,
                            "heading": section.heading,
                            "page_number": section.page_number,
                            "content": buffer,
                        }
                    )
                    buffer = piece
                else:
                    buffer = combined
        if buffer:
            rows.append(
                {
                    "sequence": len(rows) + 1,
                    "heading": section.heading,
                    "page_number": section.page_number,
                    "content": buffer,
                }
            )
    return rows


@transaction.atomic
def save_document_content(
    document: KnowledgeDocument, *, upload=None, pasted_text: str = ""
) -> None:
    """Extract and replace a draft's text/chunks atomically."""
    if upload:
        filename, file_type, file_digest, sections = extract_upload(upload)
        normalized = "\n\n".join(
            f"{section.heading + chr(10) if section.heading else ''}{section.text}"
            for section in sections
        )
        document.original_filename = filename
        document.file_type = file_type
        source_digest = file_digest
    else:
        source_digest, sections = sections_from_text(pasted_text)
        normalized = _clean_text(pasted_text)
        document.original_filename = ""
        document.file_type = "text"
    chunks = make_chunks(sections)
    if not chunks:
        raise KnowledgeIngestionError("No searchable text could be extracted.")
    document.content_text = normalized
    document.content_hash = source_digest
    document.save()
    document.chunks.all().delete()
    KnowledgeChunk.objects.bulk_create([KnowledgeChunk(document=document, **row) for row in chunks])


def search_knowledge_base(
    query: str, *, category: str | None = None, limit: int = 5, as_of=None
) -> list[dict]:
    """Lexically rank excerpts from approved documents, retaining citations."""
    terms = list(dict.fromkeys(word.casefold() for word in _WORD.findall(query) if len(word) > 2))[
        :12
    ]
    if not terms:
        return []
    limit = max(0, min(int(limit), 20))
    if not limit:
        return []
    day = as_of or timezone.localdate()
    docs = (
        KnowledgeDocument.objects.filter(
            status=KnowledgeDocument.Status.ACTIVE,
        )
        .filter(Q(effective_from__isnull=True) | Q(effective_from__lte=day))
        .filter(Q(effective_until__isnull=True) | Q(effective_until__gte=day))
    )
    if category in KnowledgeDocument.Category.values:
        docs = docs.filter(category=category)
    text_query = Q()
    for term in terms:
        text_query |= (
            Q(content__icontains=term)
            | Q(heading__icontains=term)
            | Q(document__title__icontains=term)
            | Q(document__source__icontains=term)
        )
    candidates = KnowledgeChunk.objects.filter(document__in=docs).filter(text_query)
    candidates = candidates.select_related("document")[:5_000]
    ranked = []
    for chunk in candidates:
        text = (
            f"{chunk.document.title} {chunk.document.source} {chunk.heading} {chunk.content}"
        ).casefold()
        score = sum(text.count(term) for term in terms)
        if score:
            doc = chunk.document
            ranked.append((score, doc.approved_at.timestamp() if doc.approved_at else 0, chunk))
    ranked.sort(key=lambda item: (item[0], item[1]), reverse=True)
    return [
        {
            "document_id": chunk.document_id,
            "chunk_id": chunk.pk,
            "title": chunk.document.title,
            "category": chunk.document.category,
            "category_label": chunk.document.get_category_display(),
            "version": chunk.document.version_label,
            "source": chunk.document.source,
            "source_reference": chunk.document.source_reference,
            "filename": chunk.document.original_filename,
            "heading": chunk.heading,
            "page_number": chunk.page_number,
            "excerpt": chunk.content,
            "approved_at": chunk.document.approved_at.isoformat()
            if chunk.document.approved_at
            else None,
            "effective_from": chunk.document.effective_from.isoformat()
            if chunk.document.effective_from
            else None,
            "effective_until": chunk.document.effective_until.isoformat()
            if chunk.document.effective_until
            else None,
            "score": score,
        }
        for score, _approved, chunk in ranked[:limit]
    ]
