"""Route explicit technical questions without interpreting workload numbers as SQL filters."""

import re
from dataclasses import dataclass
from typing import Literal

from app.agent.validation import fold, language_for, model_key, raw_constraints
from app.schemas.chat import ChatIntent
from app.schemas.knowledge import Topic
from app.services.sessions import Conversation

TOPIC_PATTERNS: tuple[tuple[Topic, str], ...] = (
    ("mig", r"\b(mig|multi.instance gpu)\b"),
    ("quantization", r"\b(quantiz\w*|quantis\w*|fp8|int8|int4)\b"),
    ("memory", r"\b(kv.cache|cache kv|context window|janela de contexto)\b"),
    ("fine-tuning", r"\b(fine.tun\w*|ajuste fino|lora|peft|sft)\b"),
    ("training", r"\b(train\w*|trein\w*)\b"),
    ("inference", r"\b(inference|inferenci\w*)\b"),
    ("specifications", r"\b(arquitetura|architecture|tensor cores?|transformer engine)\b"),
)
INVENTORY = r"\b(disponive\w*|available|free|livre\w*|estoque|inventario|inventory)\b"
WORKLOAD = r"\b(llama|mistral|gemma|qwen|deepseek|\d+(?:[.,]\d+)?\s*b)\b"
EXACT = r"\b(cabe|cabem|fit|roda|rodam|run|suporta|support)\b"
FUTURE = r"\b(agenda\w*|amanha|tomorrow|no futuro|in the future|quando|when)\b"
MINIMUM = (
    r"(?:(?:pelo menos|minimo|minimal|min(?:imum)?|at least)\s+(?:de\s+)?|>=\s*)\d+\s*(?:gb|gib)\b"
)


@dataclass(frozen=True)
class TechnicalIntent:
    topic: Topic
    language: Literal["pt", "en"]
    model: str | None = None
    inventory: ChatIntent | None = None
    clarification: Literal["workload", "filters", "unverified_workload"] | None = None


def technical_intent(message: str, conversation: Conversation) -> TechnicalIntent | None:
    query = fold(message)
    topic = next((topic for topic, pattern in TOPIC_PATTERNS if re.search(pattern, query)), None)
    ram_explanation = r"\b(como|how|why|por que|o que|what)\b"
    ram_effect = r"\b(afeta\w*|affect\w*|consumo|consum\w*|requisito\w*|requirements?)\b"
    if topic == "inference" and re.search(ram_explanation, query) and re.search(ram_effect, query):
        topic = "memory"

    specific_capacity = re.search(EXACT, query) and re.search(WORKLOAD, query)
    vague_capacity = bool(
        re.search(r"\b(meu modelo|my model|minha carga|my workload|meu llm|my llm)\b", query)
    )
    recommendation = bool(
        re.search(
            r"\b(qual gpu escolher|qual gpu usar|melhor gpu|best gpu|which gpu should i use)\b",
            query,
        )
    )
    if topic is None:
        if not (specific_capacity or vague_capacity or recommendation):
            return None
        topic = "inference"
    workload_unspecified = recommendation and not any(
        re.search(pattern, query) for _, pattern in TOPIC_PATTERNS
    )

    language = language_for(message, conversation.language)
    if re.search(r"\b(o que|como|diferenca|qual|quais|para|esta|treinamento)\b", query):
        language = "pt"
    elif re.search(r"\b(what|which|how|why|does|can|explain|difference|for|training)\b", query):
        language = "en"
    if re.search(r"\b(english|ingles|portugues|portuguese)\b", query):
        language = language_for(message, conversation.language)

    precision = re.search(r"\b(fp32|fp16|bf16|fp8|int8|int4|4.bit|8.bit)\b", query)
    context_or_batch = re.search(r"\b(contexto?|lote|batch|tokens?)\b", query)
    if specific_capacity and precision and context_or_batch:
        return TechnicalIntent(topic, language, clarification="unverified_workload")
    if specific_capacity or vague_capacity or workload_unspecified:
        return TechnicalIntent(topic, language, clarification="workload")

    constraints = raw_constraints(message)
    model_matches = {model_key(value) for value in constraints["model"]}
    if len(model_matches) > 1:
        return TechnicalIntent(topic, language, clarification="filters")
    model = next(iter(model_matches), None)
    if not re.search(INVENTORY, query):
        return TechnicalIntent(topic, language, model=model)

    memories = constraints["min_memory_gb"]
    if (
        len(memories) > 1
        or constraints["quantity"]
        or (memories and not re.search(MINIMUM, query))
        or any(status != "AVAILABLE" for status in constraints["status"])
        or re.search(FUTURE, query)
        or re.search(
            r"\b(nao|not|exceto|except|excluding|sem|without|menos de|less than"
            r"|at most|no maximo)\b",
            query,
        )
    ):
        return TechnicalIntent(topic, language, model=model, clarification="filters")
    if model is None and not memories:
        return TechnicalIntent(topic, language, clarification="workload")

    inventory = ChatIntent(
        operation="search",
        language=language,
        model=model,
        min_memory_gb=memories[0] if memories else None,
        status="AVAILABLE",
    )
    return TechnicalIntent(topic, language, model, inventory=inventory)
