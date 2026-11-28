import asyncio
from pathlib import Path

import pytest
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.agent.technical_intent import technical_intent
from app.db.ingest_knowledge import ingest, load_corpus
from app.db.models import Document, DocumentChunk
from app.services.knowledge import KnowledgeService, KnowledgeUnavailable
from app.services.sessions import Conversation

CORPUS = Path(__file__).resolve().parents[2] / "knowledge"


def test_corpus_exposes_bilingual_citations_and_stable_ids():
    notes = load_corpus(CORPUS)
    assert len(notes) == 7
    assert all(str(note.metadata.source_url).startswith("https://") for note in notes)
    assert all(c.content_pt != c.content_en for note in notes for c in note.chunks)
    assert [c.id for n in notes for c in n.chunks] == [
        c.id for n in load_corpus(CORPUS) for c in n.chunks
    ]


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        ("Quais GPUs disponíveis com menos de 48 GB posso usar para inferência?", "filters"),
        ("Quais GPUs disponíveis exceto A40 posso usar para inferência?", "filters"),
        ("Quais GPUs de 48 GB disponíveis servem para inferência?", "filters"),
        ("Qual GPU serve para minha carga?", "workload"),
        ("A L40S roda Llama 7B FP16 com contexto 4k?", "unverified_workload"),
    ],
)
def test_mixed_routing_rejects_unsupported_filters_and_capacity_promises(message, expected):
    intent = technical_intent(message, Conversation())
    assert intent.clarification == expected
    assert intent.inventory is None


def test_mixed_routing_extracts_only_explicit_gpu_filters():
    intent = technical_intent(
        "Quais GPUs disponíveis com pelo menos 48 GB posso considerar para inferência?",
        Conversation(),
    )
    assert intent.topic == "inference"
    assert intent.inventory.model is None
    assert intent.inventory.min_memory_gb == 48
    assert intent.inventory.status == "AVAILABLE"
    assert technical_intent("Quais GPUs têm pelo menos 48 GB?", Conversation()) is None


class FixtureEmbedder:
    model_digest = "a" * 64
    invalid = False
    batches = 0

    async def digest(self) -> str:
        return self.model_digest

    async def embed(self, inputs: list[str]) -> list[list[float]]:
        self.batches += 1
        size = 10 if self.invalid else 1024
        return [[1.0] + [0.0] * (size - 1) for _ in inputs]


@pytest.mark.integration
def test_vector_search_snapshot_digest_and_idempotence(database_engine):
    engine = database_engine
    with Session(engine) as session:
        assert session.scalar(select(func.count()).select_from(Document)) == 0, (
            "Use a dedicated test database with an empty technical corpus."
        )
    notes = load_corpus(CORPUS)
    embedder = FixtureEmbedder()
    service = KnowledgeService(engine, embedder, top_k=2)
    query = [1.0] + [0.0] * 1023
    active_digest = embedder.model_digest
    try:
        assert not service.search(active_digest, query, "inference", (), False)
        result = asyncio.run(ingest(engine, embedder, notes))
        assert result["changed"] is True
        assert result["chunks"] == sum(len(note.chunks) for note in notes)
        batches = embedder.batches
        assert asyncio.run(ingest(engine, embedder, notes))["changed"] is False
        assert embedder.batches == batches
        with Session(engine) as session:
            assert (
                session.scalar(select(func.count()).select_from(DocumentChunk)) == result["chunks"]
            )
            assert (
                session.scalar(select(func.vector_dims(DocumentChunk.embedding)).limit(1)) == 1024
            )

        hits = service.search(active_digest, query, "inference", (), False)
        assert [hit.chunk_id for hit in hits] == sorted(hit.chunk_id for hit in hits)
        assert len(hits) == 2
        assert all(hit.similarity == pytest.approx(1.0) for hit in hits)
        candidates = service.search(active_digest, query, "inference", ("l40s", "h100"), True)
        assert {model for hit in candidates for model in hit.models} == {"l40s", "h100"}

        embedder.model_digest = "b" * 64
        embedder.invalid = True
        with pytest.raises(KnowledgeUnavailable, match="dimensions"):
            asyncio.run(ingest(engine, embedder, notes))
        assert service.search(active_digest, query, "inference", (), False) == hits
        with pytest.raises(KnowledgeUnavailable, match="Reindex"):
            service.search(embedder.model_digest, query, "inference", (), False)
        embedder.invalid = False
        assert asyncio.run(ingest(engine, embedder, notes))["changed"] is True
        assert service.search(embedder.model_digest, query, "inference", (), False) == hits
    finally:
        with Session(engine) as session, session.begin():
            session.execute(delete(Document))
