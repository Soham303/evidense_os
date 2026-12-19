"""Document ingestion pipeline: extract, normalize, chunk, embed, index, and graph."""

import hashlib
import os
import re
import time
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional

from bs4 import BeautifulSoup
from docx import Document as DocxDocument
from pypdf import PdfReader
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Document, DocumentChunk, DocumentStatus, DocumentType, ProcessingJob
from app.services.providers import get_embedding_provider, tokenize


@dataclass
class ExtractedPage:
    page_number: int
    text: str


@dataclass
class ExtractedDocument:
    pages: list[ExtractedPage]
    full_text: str
    title: Optional[str] = None
    author: Optional[str] = None
    subject: Optional[str] = None
    word_count: int = 0
    character_count: int = 0


@dataclass
class ChunkDraft:
    content: str
    chunk_index: int
    start_char: int
    end_char: int
    page_numbers: list[int] = field(default_factory=list)
    section_title: Optional[str] = None


def normalize_text(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def extract_document_content(file_path: str, doc_type: DocumentType) -> ExtractedDocument:
    """Extract structured page-preserving text and metadata from supported formats."""
    pages: list[ExtractedPage] = []
    title: Optional[str] = None
    author: Optional[str] = None
    subject: Optional[str] = None

    if doc_type == DocumentType.PDF:
        reader = PdfReader(file_path)
        meta = reader.metadata
        if meta:
            title = getattr(meta, "title", None)
            author = getattr(meta, "author", None)
            subject = getattr(meta, "subject", None)
        for idx, page in enumerate(reader.pages, start=1):
            raw = page.extract_text() or ""
            cleaned = normalize_text(raw)
            if cleaned:
                pages.append(ExtractedPage(page_number=idx, text=cleaned))

    elif doc_type == DocumentType.DOCX:
        docx = DocxDocument(file_path)
        props = docx.core_properties
        title = props.title or None
        author = props.author or None
        subject = props.subject or None
        paragraphs = [p.text.strip() for p in docx.paragraphs if p.text and p.text.strip()]
        full = normalize_text("\n\n".join(paragraphs))
        # Group ~450 words per logical page
        words = full.split()
        page_size = 450
        for i in range(0, max(len(words), 1), page_size):
            chunk_text = " ".join(words[i:i + page_size]).strip()
            if chunk_text:
                pages.append(ExtractedPage(page_number=(i // page_size) + 1, text=chunk_text))

    elif doc_type == DocumentType.HTML:
        with open(file_path, "r", encoding="utf-8", errors="replace") as f:
            soup = BeautifulSoup(f.read(), "html.parser")
        if soup.title and soup.title.string:
            title = soup.title.string.strip()
        for tag in soup(["script", "style", "noscript"]):
            tag.decompose()
        cleaned = normalize_text(soup.get_text(separator="\n"))
        if cleaned:
            pages.append(ExtractedPage(page_number=1, text=cleaned))

    else:  # TXT or MARKDOWN
        with open(file_path, "r", encoding="utf-8", errors="replace") as f:
            raw = f.read()
        if doc_type == DocumentType.MARKDOWN:
            heading = re.search(r"^#\s+(.+)$", raw, flags=re.MULTILINE)
            if heading:
                title = heading.group(1).strip()
        cleaned = normalize_text(raw)
        if cleaned:
            # Respect explicit page breaks (form feed) if present
            parts = [p.strip() for p in cleaned.split("\f") if p.strip()]
            for idx, part in enumerate(parts or [cleaned], start=1):
                pages.append(ExtractedPage(page_number=idx, text=part))

    full_text = "\n\n".join(p.text for p in pages)
    return ExtractedDocument(
        pages=pages,
        full_text=full_text,
        title=title,
        author=author,
        subject=subject,
        word_count=len(full_text.split()),
        character_count=len(full_text),
    )


def _detect_heading(text: str) -> Optional[str]:
    for line in text.splitlines()[:3]:
        stripped = line.strip()
        if stripped.startswith("#"):
            return stripped.lstrip("#").strip()[:200]
        if 3 < len(stripped) < 80 and stripped.isupper():
            return stripped.title()[:200]
    return None


def chunk_pages(
    pages: list[ExtractedPage],
    strategy: str = "recursive",
    chunk_size: int = 1000,
    chunk_overlap: int = 200,
) -> list[ChunkDraft]:
    """Split extracted pages into chunks using the configured strategy while preserving page references."""
    chunk_size = max(120, int(chunk_size))
    chunk_overlap = max(0, min(int(chunk_overlap), chunk_size // 2))
    strategy = strategy.lower()

    drafts: list[ChunkDraft] = []
    global_offset = 0
    chunk_index = 0

    for page in pages:
        text = page.text
        if not text:
            continue

        if strategy == "fixed":
            step = max(1, chunk_size - chunk_overlap)
            for i in range(0, len(text), step):
                part = text[i:i + chunk_size].strip()
                if part:
                    drafts.append(ChunkDraft(
                        content=part,
                        chunk_index=chunk_index,
                        start_char=global_offset + i,
                        end_char=global_offset + i + len(part),
                        page_numbers=[page.page_number],
                        section_title=_detect_heading(part),
                    ))
                    chunk_index += 1
                if i + chunk_size >= len(text):
                    break

        elif strategy == "paragraph":
            paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
            buf = ""
            buf_start = 0
            pos = 0
            for para in paragraphs:
                if buf and len(buf) + len(para) + 2 > chunk_size:
                    drafts.append(ChunkDraft(
                        content=buf,
                        chunk_index=chunk_index,
                        start_char=global_offset + buf_start,
                        end_char=global_offset + buf_start + len(buf),
                        page_numbers=[page.page_number],
                        section_title=_detect_heading(buf),
                    ))
                    chunk_index += 1
                    overlap_tail = buf[-chunk_overlap:] if chunk_overlap else ""
                    buf = (overlap_tail + "\n\n" + para).strip() if overlap_tail else para
                    buf_start = pos
                else:
                    buf = f"{buf}\n\n{para}".strip() if buf else para
                pos += len(para) + 2
            if buf:
                drafts.append(ChunkDraft(
                    content=buf,
                    chunk_index=chunk_index,
                    start_char=global_offset + buf_start,
                    end_char=global_offset + buf_start + len(buf),
                    page_numbers=[page.page_number],
                    section_title=_detect_heading(buf),
                ))
                chunk_index += 1

        elif strategy == "semantic":
            # Group sentences by lexical similarity shift (lightweight deterministic semantic boundary detection)
            sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]
            if not sentences:
                continue
            buf_sents: list[str] = [sentences[0]]
            prev_tokens = set(tokenize(sentences[0]))
            for sent in sentences[1:]:
                cur_tokens = set(tokenize(sent))
                cur_len = sum(len(s) + 1 for s in buf_sents)
                union = prev_tokens | cur_tokens
                sim = (len(prev_tokens & cur_tokens) / len(union)) if union else 1.0
                if cur_len + len(sent) > chunk_size or (cur_len > chunk_size * 0.45 and sim < 0.08):
                    content = " ".join(buf_sents).strip()
                    drafts.append(ChunkDraft(
                        content=content,
                        chunk_index=chunk_index,
                        start_char=global_offset,
                        end_char=global_offset + len(content),
                        page_numbers=[page.page_number],
                        section_title=_detect_heading(content),
                    ))
                    chunk_index += 1
                    buf_sents = [sent]
                else:
                    buf_sents.append(sent)
                prev_tokens = prev_tokens | cur_tokens if len(prev_tokens) < 40 else cur_tokens
            if buf_sents:
                content = " ".join(buf_sents).strip()
                drafts.append(ChunkDraft(
                    content=content,
                    chunk_index=chunk_index,
                    start_char=global_offset,
                    end_char=global_offset + len(content),
                    page_numbers=[page.page_number],
                    section_title=_detect_heading(content),
                ))
                chunk_index += 1

        else:  # recursive (default): paragraph -> sentence -> char fallback
            parts = _recursive_split(text, chunk_size, chunk_overlap)
            cursor = 0
            for part in parts:
                part = part.strip()
                if not part:
                    continue
                drafts.append(ChunkDraft(
                    content=part,
                    chunk_index=chunk_index,
                    start_char=global_offset + cursor,
                    end_char=global_offset + cursor + len(part),
                    page_numbers=[page.page_number],
                    section_title=_detect_heading(part),
                ))
                chunk_index += 1
                cursor += max(1, len(part) - chunk_overlap)

        global_offset += len(text) + 2

    return drafts


def _recursive_split(text: str, chunk_size: int, chunk_overlap: int) -> list[str]:
    if len(text) <= chunk_size:
        return [text]
    for sep in ["\n\n", "\n", ". ", " "]:
        if sep in text:
            splits = text.split(sep)
            chunks: list[str] = []
            current = ""
            for s in splits:
                piece = s + (sep if sep.strip() else " ")
                if current and len(current) + len(piece) > chunk_size:
                    chunks.append(current.strip())
                    tail = current[-chunk_overlap:] if chunk_overlap else ""
                    current = (tail + piece) if tail else piece
                else:
                    current += piece
            if current.strip():
                chunks.append(current.strip())
            if all(len(c) <= chunk_size * 1.2 for c in chunks):
                return chunks
    step = max(1, chunk_size - chunk_overlap)
    return [text[i:i + chunk_size] for i in range(0, len(text), step)]


def extract_keywords(text: str, max_keywords: int = 12) -> list[str]:
    counts = Counter(tokenize(text))
    return [word for word, _ in counts.most_common(max_keywords)]


async def process_document(db: AsyncSession, document: Document) -> ProcessingJob:
    """Execute the full idempotent ingestion pipeline for a document."""
    t0 = time.perf_counter()
    job = ProcessingJob(
        document_id=document.id,
        workspace_id=document.workspace_id,
        job_type="ingestion",
        status=DocumentStatus.EXTRACTING,
        progress=10,
        current_step="extracting_text",
        started_at=datetime.now(timezone.utc),
    )
    db.add(job)
    document.status = DocumentStatus.EXTRACTING
    document.processing_started_at = datetime.now(timezone.utc)
    document.error_message = None
    await db.flush()

    try:
        if not os.path.exists(document.storage_path):
            raise FileNotFoundError(f"Stored file missing at {document.storage_path}")

        # 1. Extract text & metadata
        extracted = extract_document_content(document.storage_path, document.document_type)
        document.title = document.title or extracted.title or document.original_filename
        document.author = document.author or extracted.author
        document.subject = document.subject or extracted.subject
        document.page_count = len(extracted.pages)
        document.word_count = extracted.word_count
        document.character_count = extracted.character_count
        document.extracted_text = extracted.full_text[:250_000]  # cap stored preview text

        # 2. Chunk text
        job.status = DocumentStatus.CHUNKING
        job.progress = 40
        job.current_step = "chunking"
        document.status = DocumentStatus.CHUNKING
        await db.flush()

        drafts = chunk_pages(
            extracted.pages,
            strategy=document.chunking_strategy,
            chunk_size=document.chunk_size,
            chunk_overlap=document.chunk_overlap,
        )

        # Idempotency: remove previous chunks before reinserting
        await db.execute(delete(DocumentChunk).where(DocumentChunk.document_id == document.id))

        # 3. Generate embeddings
        job.status = DocumentStatus.EMBEDDING
        job.progress = 65
        job.current_step = "embedding"
        document.status = DocumentStatus.EMBEDDING
        await db.flush()

        embedder = get_embedding_provider()
        vectors = await embedder.embed_texts([d.content for d in drafts]) if drafts else []

        # 4. Store chunks + vectors + keywords
        job.status = DocumentStatus.INDEXING
        job.progress = 85
        job.current_step = "indexing"
        document.status = DocumentStatus.INDEXING
        await db.flush()

        for draft, vec in zip(drafts, vectors):
            chunk = DocumentChunk(
                document_id=document.id,
                workspace_id=document.workspace_id,
                content=draft.content,
                content_hash=hashlib.sha256(draft.content.encode("utf-8")).hexdigest(),
                token_count=len(draft.content.split()),
                character_count=len(draft.content),
                chunk_index=draft.chunk_index,
                start_char=draft.start_char,
                end_char=draft.end_char,
                start_page=draft.page_numbers[0] if draft.page_numbers else None,
                end_page=draft.page_numbers[-1] if draft.page_numbers else None,
                page_numbers=draft.page_numbers,
                section_title=draft.section_title,
                chunking_strategy=document.chunking_strategy,
                embedding_model=embedder.name,
                embedding=vec,
                keywords=extract_keywords(draft.content),
            )
            db.add(chunk)

        document.chunk_count = len(drafts)
        document.vector_count = len(vectors)
        document.embedding_model = embedder.name
        await db.flush()

        # 5. Extract entities & update knowledge graph
        from app.services.knowledge_graph import extract_and_store_graph_for_document
        entity_count = await extract_and_store_graph_for_document(db, document, extracted.full_text)
        document.entity_count = entity_count

        elapsed_ms = int((time.perf_counter() - t0) * 1000)
        document.status = DocumentStatus.COMPLETED
        document.processing_completed_at = datetime.now(timezone.utc)
        document.processing_duration_ms = elapsed_ms

        job.status = DocumentStatus.COMPLETED
        job.progress = 100
        job.current_step = "completed"
        job.completed_at = datetime.now(timezone.utc)
        job.duration_ms = elapsed_ms
        await db.flush()
        return job

    except Exception as exc:
        elapsed_ms = int((time.perf_counter() - t0) * 1000)
        document.status = DocumentStatus.FAILED
        document.error_message = str(exc)[:1000]
        document.processing_duration_ms = elapsed_ms

        job.status = DocumentStatus.FAILED
        job.current_step = "failed"
        job.error_message = str(exc)[:1000]
        job.completed_at = datetime.now(timezone.utc)
        job.duration_ms = elapsed_ms
        await db.flush()
        return job
