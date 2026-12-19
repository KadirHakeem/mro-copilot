"""Load PDFs from data/raw, chunk them page by page, embed locally, store in Postgres.

Usage:  python -m app.ingest            (from backend/)
"""
import json
import re

from pypdf import PdfReader

from .config import RAW_DIR, SOURCES_FILE
from .db import connect, to_vector_literal
from .llm import embed

CHUNK_CHARS = 1200
OVERLAP_CHARS = 200
BATCH = 32


def clean(text: str) -> str:
    text = text.replace("\x00", " ")
    text = re.sub(r"-\n(\w)", r"\1", text)      # re-join hyphenated line breaks
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def chunk_text(text: str, size: int = CHUNK_CHARS, overlap: int = OVERLAP_CHARS) -> list[str]:
    """Split text into overlapping chunks, preferring to break at sentence or line ends."""
    if overlap >= size:
        raise ValueError("overlap must be smaller than size")
    text = text.strip()
    if not text:
        return []
    chunks, start = [], 0
    while start < len(text):
        end = min(start + size, len(text))
        if end < len(text):
            window = text[start:end]
            cut = max(window.rfind(". "), window.rfind("\n"))
            if cut > size // 2:
                end = start + cut + 1
        piece = text[start:end].strip()
        if piece:
            chunks.append(piece)
        if end >= len(text):
            break
        start = end - overlap
    return chunks


def load_sources() -> dict:
    if SOURCES_FILE.exists():
        return {s["file_name"]: s for s in json.loads(SOURCES_FILE.read_text())}
    return {}


def ingest_file(conn, pdf_path, meta: dict) -> int:
    title = meta.get("title", pdf_path.stem)
    with conn.cursor() as cur:
        cur.execute("DELETE FROM documents WHERE file_name = %s", (pdf_path.name,))
        cur.execute(
            "INSERT INTO documents (file_name, title, source_url) VALUES (%s, %s, %s) RETURNING id",
            (pdf_path.name, title, meta.get("source_url")),
        )
        doc_id = cur.fetchone()[0]

    rows = []  # (page, chunk_index, content)
    reader = PdfReader(str(pdf_path))
    for page_no, page in enumerate(reader.pages, start=1):
        for i, piece in enumerate(chunk_text(clean(page.extract_text() or ""))):
            rows.append((page_no, i, piece))

    for b in range(0, len(rows), BATCH):
        batch = rows[b : b + BATCH]
        vectors = embed([r[2] for r in batch])
        with conn.cursor() as cur:
            cur.executemany(
                "INSERT INTO chunks (document_id, page, chunk_index, content, embedding) "
                "VALUES (%s, %s, %s, %s, %s::vector)",
                [(doc_id, p, i, c, to_vector_literal(v)) for (p, i, c), v in zip(batch, vectors)],
            )
        conn.commit()
        print(f"  {pdf_path.name}: {min(b + BATCH, len(rows))}/{len(rows)} chunks")
    return len(rows)


def main() -> None:
    pdfs = sorted(RAW_DIR.glob("*.pdf"))
    if not pdfs:
        print(f"No PDFs in {RAW_DIR}. See docs/sources.md.")
        return
    sources = load_sources()
    with connect() as conn:
        for pdf in pdfs:
            print(f"Ingesting {pdf.name} ...")
            n = ingest_file(conn, pdf, sources.get(pdf.name, {}))
            print(f"Done: {n} chunks")


if __name__ == "__main__":
    main()
