"""RAG chunking, ingestion, and pgvector semantic search over HR/IT policy docs."""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from pathlib import Path

logger = logging.getLogger(__name__)


@dataclass
class PolicyChunk:
    source_file: str
    doc_title: str
    section: str
    chunk_index: int
    content: str
    metadata: dict


@dataclass
class RetrievedChunk:
    source_file: str
    doc_title: str
    section: str
    content: str
    similarity: float
    doc_id: str | None = None

    def to_dict(self) -> dict:
        return {
            "source_file": self.source_file,
            "doc_title": self.doc_title,
            "doc_id": self.doc_id,
            "section": self.section,
            "similarity": round(self.similarity, 4),
            "excerpt": self.content[:260] + ("..." if len(self.content) > 260 else ""),
        }


def parse_markdown_policy(path: Path, max_chars: int = 900) -> list[PolicyChunk]:
    """Split a policy markdown document by ``##`` section headers preserving metadata."""
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()

    doc_title = path.stem.replace("_", " ").title()
    doc_id = None
    for line in lines:
        if line.startswith("# "):
            doc_title = line[2:].strip()
            break
    id_match = re.search(r"\*\*Document ID:\*\*\s*([A-Z0-9-]+)", text)
    if id_match:
        doc_id = id_match.group(1)

    sections: list[tuple[str, str]] = []
    current_section = "Overview"
    buffer: list[str] = []

    for line in lines:
        if line.startswith("# "):
            continue
        if line.startswith("## "):
            body = "\n".join(buffer).strip()
            if body:
                sections.append((current_section, body))
            current_section = line[3:].strip()
            buffer = []
        else:
            buffer.append(line)

    tail = "\n".join(buffer).strip()
    if tail:
        sections.append((current_section, tail))

    chunks: list[PolicyChunk] = []
    chunk_idx = 0
    for section, body in sections:
        # Skip header-only metadata block if tiny
        if section == "Overview" and len(body) < 120:
            continue

        # Sub-split very long sections on blank lines while preserving section context
        if len(body) <= max_chars:
            parts = [body]
        else:
            paragraphs = [p.strip() for p in re.split(r"\n\s*\n", body) if p.strip()]
            parts = []
            cur = ""
            for p in paragraphs:
                if cur and len(cur) + len(p) + 2 > max_chars:
                    parts.append(cur)
                    cur = p
                else:
                    cur = f"{cur}\n\n{p}".strip()
            if cur:
                parts.append(cur)

        for part in parts:
            formatted = f"{doc_title} — {section}\n{part}"
            chunks.append(
                PolicyChunk(
                    source_file=path.name,
                    doc_title=doc_title,
                    section=section,
                    chunk_index=chunk_idx,
                    content=formatted,
                    metadata={"doc_id": doc_id, "section": section},
                )
            )
            chunk_idx += 1

    return chunks


def ingest_policies(docs_dir: Path | None = None, *, force: bool = False) -> dict:
    """Index all markdown policy docs in ``docs/`` into Postgres ``policy_chunks``."""
    from app.config import get_settings
    from app.db import get_db_connection
    from app.embeddings import embed_texts

    settings = get_settings()
    directory = Path(docs_dir or settings.docs_dir)
    if not directory.exists():
        raise FileNotFoundError(f"Policy docs directory not found: {directory}")

    with get_db_connection(with_vector=True) as conn, conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) AS cnt FROM policy_chunks;")
        existing = cur.fetchone()["cnt"]
        if existing > 0 and not force:
            logger.info("policy_chunks already populated (%d rows); skipping re-ingest.", existing)
            return {"status": "skipped", "existing_chunks": existing}

        md_files = sorted(directory.glob("*.md"))
        all_chunks: list[PolicyChunk] = []
        for md in md_files:
            all_chunks.extend(parse_markdown_policy(md))

        if not all_chunks:
            return {"status": "empty", "files": 0, "chunks": 0}

        vectors = embed_texts([c.content for c in all_chunks])

        if force:
            cur.execute("TRUNCATE TABLE policy_chunks RESTART IDENTITY;")

        for chunk, vec in zip(all_chunks, vectors):
            cur.execute(
                """
                INSERT INTO policy_chunks
                    (source_file, doc_title, section, chunk_index, content, embedding, metadata)
                VALUES (%s, %s, %s, %s, %s, %s, %s::jsonb)
                ON CONFLICT (source_file, chunk_index) DO UPDATE SET
                    doc_title = EXCLUDED.doc_title,
                    section = EXCLUDED.section,
                    content = EXCLUDED.content,
                    embedding = EXCLUDED.embedding,
                    metadata = EXCLUDED.metadata;
                """,
                (
                    chunk.source_file,
                    chunk.doc_title,
                    chunk.section,
                    chunk.chunk_index,
                    chunk.content,
                    vec,
                    json.dumps(chunk.metadata),
                ),
            )
        conn.commit()

    logger.info("Ingested %d policy chunks from %d files.", len(all_chunks), len(md_files))
    return {"status": "ingested", "files": len(md_files), "chunks": len(all_chunks)}


def search_policies(
    query: str,
    top_k: int | None = None,
    min_similarity: float | None = None,
) -> list[RetrievedChunk]:
    """Perform cosine similarity search against ``pgvector`` policy chunks."""
    from app.config import get_settings
    from app.db import get_db_connection
    from app.embeddings import embed_query

    settings = get_settings()
    k = top_k or settings.rag_top_k
    threshold = settings.rag_min_similarity if min_similarity is None else min_similarity

    query_vec = embed_query(query)
    with get_db_connection(with_vector=True) as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT
                source_file,
                doc_title,
                section,
                content,
                metadata,
                1 - (embedding <=> %s) AS similarity
            FROM policy_chunks
            ORDER BY embedding <=> %s
            LIMIT %s;
            """,
            (query_vec, query_vec, k),
        )
        rows = cur.fetchall()

    results: list[RetrievedChunk] = []
    for row in rows:
        sim = float(row["similarity"])
        if sim >= threshold:
            meta = row["metadata"] or {}
            results.append(
                RetrievedChunk(
                    source_file=row["source_file"],
                    doc_title=row["doc_title"],
                    section=row["section"],
                    content=row["content"],
                    similarity=sim,
                    doc_id=meta.get("doc_id"),
                )
            )
    return results
