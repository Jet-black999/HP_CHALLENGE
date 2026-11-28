"""Embedding and read-only retrieval for the curated corpus."""

import asyncio
import math
from dataclasses import dataclass
from typing import Protocol

import httpx
from sqlalchemy import Engine, Float, String, bindparam, select, text
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Session

from app.db.models import Document, DocumentChunk
from app.db.vector import EMBEDDING_DIMENSION, Vector
from app.schemas.knowledge import Topic


class KnowledgeUnavailable(Exception):
    """The technical index cannot be queried safely."""


class Embedder(Protocol):
    async def digest(self) -> str: ...
    async def embed(self, inputs: list[str]) -> list[list[float]]: ...


def validate_vectors(vectors: list[list[float]], expected: int) -> None:
    if len(vectors) != expected or any(
        len(vector) != EMBEDDING_DIMENSION
        or any(not math.isfinite(component) for component in vector)
        or not any(vector)
        for vector in vectors
    ):
        raise KnowledgeUnavailable("Invalid embedding count, dimensions or vector values.")


class OllamaEmbedder:
    def __init__(self, base_url: str, model: str, timeout: float):
        self.client = httpx.AsyncClient(base_url=base_url, timeout=timeout, trust_env=False)
        self.model = model if ":" in model.rsplit("/", 1)[-1] else f"{model}:latest"

    async def digest(self) -> str:
        try:
            response = await self.client.get("/api/tags")
            response.raise_for_status()
            for model in response.json()["models"]:
                if (model.get("model") or model.get("name")) == self.model:
                    digest = model["digest"].removeprefix("sha256:")
                    if len(digest) == 64 and all(c in "0123456789abcdef" for c in digest):
                        return digest
        except (httpx.HTTPError, ValueError, TypeError, KeyError, AttributeError) as exc:
            raise KnowledgeUnavailable("Could not resolve the installed embedding model.") from exc
        raise KnowledgeUnavailable("The configured embedding model is missing.")

    async def embed(self, inputs: list[str]) -> list[list[float]]:
        try:
            response = await self.client.post(
                "/api/embed",
                json={"model": self.model, "input": inputs, "truncate": False, "keep_alive": "2m"},
            )
            response.raise_for_status()
            vectors = response.json()["embeddings"]
            validate_vectors(vectors, len(inputs))
            return vectors
        except (httpx.HTTPError, ValueError, TypeError, KeyError) as exc:
            raise KnowledgeUnavailable("Could not generate technical embeddings.") from exc

    async def close(self) -> None:
        await self.client.aclose()


@dataclass(frozen=True)
class TechnicalHit:
    chunk_id: str
    title: str
    url: str
    revision: str
    content_en: str
    content_pt: str
    models: tuple[str, ...]
    similarity: float

    def excerpt(self, language: str) -> str:
        return self.content_en if language == "en" else self.content_pt


class KnowledgeService:
    def __init__(self, engine: Engine, embedder: Embedder, top_k: int):
        self.engine = engine
        self.embedder = embedder
        self.top_k = top_k

    async def embed_query(self, question: str) -> tuple[str, list[float]]:
        digest = await self.embedder.digest()
        vectors = await self.embedder.embed([question])
        validate_vectors(vectors, 1)
        if await self.embedder.digest() != digest:
            raise KnowledgeUnavailable("The embedding model changed during the query.")
        return digest, vectors[0]

    async def retrieve(
        self,
        digest: str,
        vector: list[float],
        topic: Topic,
        models: tuple[str, ...] = (),
        *,
        per_model: bool = False,
    ) -> list[TechnicalHit]:
        return await asyncio.to_thread(self.search, digest, vector, topic, models, per_model)

    def search(
        self,
        digest: str,
        vector: list[float],
        topic: Topic,
        models: tuple[str, ...],
        per_model: bool,
    ) -> list[TechnicalHit]:
        # The digest check and ranking see the same corpus snapshot.
        with Session(self.engine) as session:
            session.execute(text("SET TRANSACTION READ ONLY"))
            digests = set(session.scalars(select(Document.embedding_digest).distinct()))
            if not digests:
                return []
            if digests != {digest}:
                raise KnowledgeUnavailable("Reindex the corpus for the installed embedding model.")

            distance = DocumentChunk.embedding.op("<=>", return_type=Float())(
                bindparam("query_embedding", type_=Vector())
            ).label("distance")
            chunks = (
                select(
                    DocumentChunk.id,
                    Document.title,
                    Document.source_url,
                    Document.source_version,
                    DocumentChunk.content_en,
                    DocumentChunk.content_pt,
                    DocumentChunk.models,
                    distance,
                )
                .join(Document, Document.id == DocumentChunk.document_id)
                .where(DocumentChunk.topics.contains([topic]))
            )
            if models:
                chunks = chunks.where(
                    DocumentChunk.models.overlap(bindparam("models", type_=ARRAY(String(32))))
                )
            # The corpus is small. Exact distance is sorted once, using stable IDs for ties.
            chunks = chunks.order_by(distance, DocumentChunk.id)
            if not per_model:
                chunks = chunks.limit(self.top_k)
            rows = session.execute(chunks, {"query_embedding": vector, "models": list(models)})
            hits = [
                TechnicalHit(
                    row.id,
                    row.title,
                    row.source_url,
                    row.source_version,
                    row.content_en,
                    row.content_pt,
                    tuple(row.models),
                    1 - row.distance,
                )
                for row in rows
            ]
            if not per_model:
                return hits
            best_by_model: dict[str, TechnicalHit] = {}
            for hit in hits:
                for model in hit.models:
                    if model in models:
                        best_by_model.setdefault(model, hit)
            return list(dict.fromkeys(best_by_model.values()))
