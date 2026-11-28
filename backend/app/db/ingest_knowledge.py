"""Publish a complete, curated corpus snapshot. Invoke explicitly after migrations."""

import argparse
import asyncio
import hashlib
import re
import tomllib
from dataclasses import dataclass
from pathlib import Path

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    TypeAdapter,
    ValidationError,
    field_validator,
)
from sqlalchemy import Engine, delete, select, text
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.db.models import Document, DocumentChunk
from app.db.session import build_engine
from app.schemas.knowledge import Topic
from app.services.knowledge import Embedder, KnowledgeUnavailable, OllamaEmbedder, validate_vectors

SLUG = re.compile(r"[a-z0-9][a-z0-9-]{0,62}")
SECTION = re.compile(r"^## ([a-z0-9-]+)\s*$", re.MULTILINE)
LANGUAGE_BLOCKS = re.compile(r"^### en\n\s*(.+?)\n### pt\n\s*(.+)$", re.DOTALL)
MODEL_KEYS = {"a100", "h100", "l40s", "a40", "rtx4090"}
TOPIC = TypeAdapter(Topic)


class NoteMetadata(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=256)
    source_url: HttpUrl
    source_version: str = Field(min_length=1, max_length=128)
    models: list[str]
    topics: list[Topic] = Field(default_factory=list)

    @field_validator("source_url")
    @classmethod
    def require_https(cls, url: HttpUrl) -> HttpUrl:
        if url.scheme != "https" or url.username or url.password:
            raise ValueError("Source URL must use HTTPS and omit credentials.")
        return url

    @field_validator("models")
    @classmethod
    def known_models(cls, models: list[str]) -> list[str]:
        if not set(models).issubset(MODEL_KEYS) or len(models) > 1:
            raise ValueError("Use at most one supported GPU model per note.")
        return models


@dataclass(frozen=True)
class Chunk:
    id: str
    content_en: str
    content_pt: str
    topics: list[Topic]


@dataclass(frozen=True)
class Note:
    id: str
    checksum: str
    metadata: NoteMetadata
    chunks: list[Chunk]


def load_corpus(directory: Path) -> list[Note]:
    notes = []
    for path in sorted(directory.glob("*.md")):
        if not SLUG.fullmatch(path.stem):
            raise ValueError(f"Invalid note identifier: {path.name}")
        raw = path.read_bytes()
        source = raw.decode("utf-8")
        header, separator, body = source.removeprefix("+++\n").partition("\n+++\n")
        if not source.startswith("+++\n") or not separator:
            raise ValueError(f"Missing TOML metadata: {path.name}")
        metadata = NoteMetadata.model_validate(tomllib.loads(header))
        preface, *sections = SECTION.split(body.strip())
        if preface.strip() or not sections:
            raise ValueError(f"Missing or invalid sections: {path.name}")
        chunks = []
        for key, content in zip(sections[::2], sections[1::2], strict=True):
            match = LANGUAGE_BLOCKS.fullmatch(content.strip())
            if not SLUG.fullmatch(key) or not match:
                raise ValueError(f"Invalid bilingual section: {path.name}/{key}")
            topics = metadata.topics or [TOPIC.validate_python(key)]
            en, pt = (value.strip() for value in match.groups())
            if not en or not pt or max(len(en), len(pt)) > 1000:
                raise ValueError(f"Section text missing or too long: {path.name}/{key}")
            chunks.append(Chunk(f"{path.stem}:{key}", en, pt, topics))
        if len({chunk.id for chunk in chunks}) != len(chunks):
            raise ValueError(f"Duplicate section identifiers: {path.name}")
        notes.append(Note(path.stem, hashlib.sha256(raw).hexdigest(), metadata, chunks))
    if not notes:
        raise ValueError("No technical Markdown notes found.")
    return notes


def corpus_state(session: Session) -> dict[str, tuple[str, str]]:
    rows = session.execute(select(Document.id, Document.checksum, Document.embedding_digest))
    return {doc: (checksum, digest) for doc, checksum, digest in rows}


async def ingest(engine: Engine, embedder: Embedder, notes: list[Note]) -> dict:
    if not notes:
        raise ValueError("Refusing to publish an empty corpus.")
    digest = await embedder.digest()
    desired = {note.id: (note.checksum, digest) for note in notes}
    chunk_count = sum(len(note.chunks) for note in notes)
    result = {"documents": len(notes), "chunks": chunk_count, "embedding_digest": digest}
    with Session(engine) as session:
        original = corpus_state(session)
    if original == desired:
        return {**result, "changed": False}

    inputs = [
        f"{note.metadata.title}\n{chunk.content_en}\n{chunk.content_pt}"
        for note in notes
        for chunk in note.chunks
    ]
    vectors = []
    for start in range(0, len(inputs), 4):
        batch = inputs[start : start + 4]
        embedded = await embedder.embed(batch)
        validate_vectors(embedded, len(batch))
        vectors.extend(embedded)
    if await embedder.digest() != digest:
        raise KnowledgeUnavailable("Embedding model changed during ingestion. Retry.")

    with engine.connect().execution_options(isolation_level="READ COMMITTED") as connection:
        with Session(connection) as session, session.begin():
            # Serialize publishers while letting readers use the previous snapshot.
            session.execute(text("LOCK TABLE documents IN SHARE ROW EXCLUSIVE MODE"))
            current = corpus_state(session)
            if current == desired:
                return {**result, "changed": False}
            if current != original:
                raise KnowledgeUnavailable("The corpus changed during ingestion. Retry.")
            session.execute(delete(Document))
            for note in notes:
                session.add(
                    Document(
                        id=note.id,
                        title=note.metadata.title,
                        source_url=str(note.metadata.source_url),
                        source_version=note.metadata.source_version,
                        checksum=note.checksum,
                        embedding_digest=digest,
                    )
                )
            session.flush()
            chunks = [(note, chunk) for note in notes for chunk in note.chunks]
            for (note, chunk), vector in zip(chunks, vectors, strict=True):
                session.add(
                    DocumentChunk(
                        id=chunk.id,
                        document_id=note.id,
                        content_en=chunk.content_en,
                        content_pt=chunk.content_pt,
                        models=note.metadata.models,
                        topics=chunk.topics,
                        embedding=vector,
                    )
                )
    return {**result, "changed": True}


async def run(directory: Path) -> None:
    settings = Settings()
    notes = load_corpus(directory)
    engine = build_engine(settings.database_url.get_secret_value())
    embedder = OllamaEmbedder(settings.ollama_base_url, settings.embedding_model, timeout=90)
    try:
        result = await ingest(engine, embedder, notes)
        print(result)
    finally:
        await embedder.close()
        engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", type=Path, default=Path("knowledge"))
    args = parser.parse_args()
    try:
        asyncio.run(run(args.corpus))
    except (KnowledgeUnavailable, ValidationError, ValueError) as exc:
        parser.exit(1, f"Technical corpus ingestion failed: {exc}\n")


if __name__ == "__main__":
    main()
