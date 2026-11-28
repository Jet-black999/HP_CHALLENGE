"""Assemble technical answers exclusively from curated excerpts and fresh SQL evidence."""

import asyncio
from collections import Counter
from datetime import UTC, datetime
from typing import Protocol

from sqlalchemy.exc import SQLAlchemyError

from app.agent.rendering import render
from app.agent.technical_intent import TechnicalIntent
from app.agent.validation import model_key
from app.core.errors import ChatError
from app.schemas.chat import DevicesEvidence, ToolEvidence, UnknownEvidence
from app.schemas.knowledge import TechnicalData, TechnicalEvidence, TechnicalSource
from app.schemas.telemetry import RunRecord
from app.services.knowledge import KnowledgeService, KnowledgeUnavailable, TechnicalHit
from app.services.telemetry import span


class SourceSelector(Protocol):
    async def choose_technical_sources(
        self, question: str, hits: list[TechnicalHit], *, candidates: bool
    ) -> list[str]: ...


def clarify(intent: TechnicalIntent) -> str:
    if intent.clarification == "unverified_workload":
        return (
            "The technical sources do not establish compatibility for this exact configuration."
            if intent.language == "en"
            else "As fontes técnicas não confirmam compatibilidade para essa configuração exata."
        )
    if intent.clarification == "filters":
        return (
            "Specify one GPU model or a minimum VRAM per device. "
            "Use a separate question for an exact quantity or future availability."
            if intent.language == "en"
            else "Especifique um modelo de GPU ou um mínimo de VRAM por placa. "
            "Consulte uma quantidade exata ou disponibilidade futura em outra pergunta."
        )
    return (
        "Specify the workload and a minimum VRAM per device or a GPU model. "
        "For compatibility, include the model name or size, precision and context or batch size."
        if intent.language == "en"
        else "Especifique a carga e um mínimo de VRAM por placa ou um modelo de GPU. "
        "Para avaliar compatibilidade, informe o nome ou tamanho do modelo de IA, "
        "a precisão e o contexto ou tamanho do lote."
    )


def select_hits(hits: list[TechnicalHit], ids: list[str]) -> list[TechnicalHit]:
    allowed = {hit.chunk_id for hit in hits}
    if not isinstance(ids, list) or any(
        not isinstance(key, str) or key not in allowed for key in ids
    ):
        raise KnowledgeUnavailable("The model selected an invalid source.")
    selected = set(ids)
    return [hit for hit in hits if hit.chunk_id in selected]


async def technical_answer(
    knowledge: KnowledgeService,
    selector: SourceSelector,
    intent: TechnicalIntent,
    question: str,
    trace: RunRecord,
    inventory: DevicesEvidence | UnknownEvidence | None,
    deadline: float,
) -> tuple[str, str, list[ToolEvidence]]:
    language = intent.language
    en = language == "en"
    evidence: list[ToolEvidence] = [inventory] if inventory is not None else []
    if isinstance(inventory, UnknownEvidence) or (
        inventory is not None and not inventory.data.devices
    ):
        answer, status = render(intent.inventory, inventory)
        return answer, status, evidence
    if inventory is None:
        models = (intent.model,) if intent.model else ()
    else:
        models = tuple(sorted({model_key(device.model) for device in inventory.data.devices}))

    lookup = {"topic": intent.topic, "models": list(models)}
    unavailable = False
    hits: list[TechnicalHit] = []
    # Reserve time to render the verified SQL part if the optional technical step stalls.
    try:
        async with asyncio.timeout_at(deadline):
            with span(trace.tool_calls, "embed_technical_query"):
                digest, vector = await knowledge.embed_query(question)
            with span(trace.tool_calls, "search_technical_docs", arguments=lookup) as call:
                hits = await knowledge.retrieve(
                    digest, vector, intent.topic, models, per_model=inventory is not None
                )
                queried_at = datetime.now(UTC)
                call.evidence_ids = [hit.chunk_id for hit in hits]
            if hits:
                with span(trace.llm_calls, "technical_source_selection"):
                    ids = await selector.choose_technical_sources(
                        question, hits, candidates=inventory is not None
                    )
                    hits = select_hits(hits, ids)
    except (
        KnowledgeUnavailable,
        SQLAlchemyError,
        ChatError,
        TimeoutError,
        ValueError,
        KeyError,
        TypeError,
    ):
        unavailable = True
        hits = []

    if not hits:
        if unavailable:
            note = (
                "Technical sources are temporarily unavailable."
                if en
                else "As fontes técnicas estão temporariamente indisponíveis."
            )
        else:
            note = (
                "I did not find enough technical evidence to answer that question."
                if en
                else "Não encontrei evidência técnica suficiente para responder à pergunta."
            )
        if inventory is not None:
            answer, status = render(intent.inventory, inventory)
            return f"{answer}\n\n{note}", status, evidence
        return note, "no_data", evidence

    sources = [
        TechnicalSource(
            chunk_id=hit.chunk_id,
            title=hit.title,
            url=hit.url,
            revision=hit.revision,
            excerpt=hit.excerpt(language),
            similarity=hit.similarity,
        )
        for hit in hits
    ]
    evidence.append(
        TechnicalEvidence(
            arguments=lookup,
            data=TechnicalData(queried_at=queried_at, chunks=sources),
        )
    )
    if inventory is None:
        answer = "\n\n".join(f"{source.excerpt} [{i}]" for i, source in enumerate(sources, 1))
        return answer, "answered", evidence

    counts = Counter((d.model, d.memory_gb) for d in inventory.data.devices)
    lines = [
        "Candidates from the simulated inventory:" if en else "Candidatas no inventário simulado:"
    ]
    for (name, memory), count in sorted(counts.items()):
        for index, hit in enumerate(hits, 1):
            if model_key(name) in hit.models:
                availability = (
                    "available" if en else ("disponível" if count == 1 else "disponíveis")
                )
                memory_unit = "per device" if en else "por placa"
                lines.append(
                    f"• {name} — {count} {availability}, {memory} GB {memory_unit}. "
                    f"{hit.excerpt(language)} [{index}]"
                )
                break
    guidance = (
        "Check the model size, precision and context or batch size for your workload."
        if en
        else "Confirme o tamanho do modelo, a precisão e o contexto ou lote da sua carga."
    )
    lines.append(guidance)
    return "\n\n".join(lines), "answered", evidence
