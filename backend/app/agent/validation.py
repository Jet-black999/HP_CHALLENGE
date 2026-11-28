import re
import unicodedata

from app.schemas.chat import ChatIntent, ToolProposal
from app.services.sessions import Conversation

OPERATIONS = {
    "list_models": "list_gpu_models",
    "summary": "get_inventory_summary",
    "search": "search_gpu_devices",
    "availability": "check_availability",
}
WORDS = {
    "zero": 0,
    "um": 1,
    "uma": 1,
    "one": 1,
    "dois": 2,
    "duas": 2,
    "two": 2,
    "tres": 3,
    "three": 3,
    "quatro": 4,
    "four": 4,
    "cinco": 5,
    "five": 5,
    "seis": 6,
    "six": 6,
    "sete": 7,
    "seven": 7,
    "oito": 8,
    "eight": 8,
    "nove": 9,
    "nine": 9,
    "dez": 10,
    "ten": 10,
}
MODEL_PATTERN = r"\b(?:nvidia\s+)?(?:rtx\s*\d{3,4}|[a-z]\d{2,3}s?)\b"


def fold(text: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFD", text.lower()) if not unicodedata.combining(c)
    )


def model_key(value: str | None) -> str | None:
    if value is None:
        return None
    return re.sub(r"\s+", "", fold(value).removeprefix("nvidia "))


def language_for(message: str, previous: str) -> str:
    normalized = fold(message)
    if re.search(r"\b(english|ingles)\b", normalized):
        return "en"
    if re.search(r"\b(portugues|portuguese)\b", normalized):
        return "pt"
    if re.search(
        r"\b(quais|quantas|quantos|existem|disponiveis|disponivel|tem|tres|duas|memoria)\b",
        normalized,
    ):
        return "pt"
    if re.search(r"\b(which|what|how|are|available|free|two|three|list|show)\b", normalized):
        return "en"
    return previous


def clarification(language: str, reason: str = "ambiguous") -> ChatIntent:
    return ChatIntent(operation="clarify", language=language, reason=reason)


def preflight(
    message: str, conversation: Conversation, *, allow_technical: bool = False
) -> ChatIntent | None:
    text = fold(message)
    language = language_for(message, conversation.language)
    if re.search(
        r"\b(reserv\w*|book\w*|allocate|alocar|delete|drop|insert|update|truncate|shell|sudo"
        r")\b"
        r"|ignore.{0,35}(instruc|instruction|previous|anterior)|https?://",
        text,
    ):
        return ChatIntent(operation="unsupported", language=language, reason="scope")
    if not allow_technical and re.search(
        r"\b(inference|inferenci\w*|training|treinamento|fine.tuning)\b", text
    ):
        return ChatIntent(operation="unsupported", language=language, reason="scope")
    if re.search(
        r"\b(mais de|menos de|more than|less than|entre|between|no maximo|at most)\b|[<>](?!=)",
        text,
    ):
        return clarification(language)
    if re.search(r"\b(not available|indisponive\w*|nao.{0,15}disponive\w*)\b", text):
        return clarification(language)
    clean = re.sub(MODEL_PATTERN, "", text)
    clean = re.sub(r"\b\d+\s*(?:gb|gib)\b", "", clean)
    if re.search(r"-\s*\d|\b\d+[.,]\d+\b", clean):
        return clarification(language)
    constraints = raw_constraints(message)
    if (
        re.search(r"\b(quando|when|previsao|forecast)\b", text)
        and re.search(r"\b(disponive\w*|available|free|livre\w*)\b", text)
        and len(set(constraints["model"])) == 1
        and not constraints["quantity"]
        and len(set(constraints["min_memory_gb"])) <= 1
    ):
        # This explicit date-query pattern reads recorded estimates, without asking
        # the model to guess an operation or a future release time.
        return ChatIntent(
            operation="search",
            language=language,
            model=constraints["model"][0],
            min_memory_gb=constraints["min_memory_gb"][0] if constraints["min_memory_gb"] else None,
            reason="future",
        )
    return None


def is_followup(message: str) -> bool:
    return bool(
        re.search(r"^(e|and|what about|how about)\b|\b(delas|deles|those|them)\b", fold(message))
    )


def raw_constraints(message: str) -> dict:
    text = fold(message)
    models = re.findall(MODEL_PATTERN, text)
    memories = [int(n) for n in re.findall(r"\b(\d+)\s*(?:gb|gib)\b", text)]
    clean = re.sub(MODEL_PATTERN, "", text)
    clean = re.sub(r"\b\d+\s*(?:gb|gib)\b", "", clean)
    quantities = [int(n) for n in re.findall(r"\b\d+\b", clean)]
    quantities += [WORDS[w] for w in re.findall(r"\b[a-z]+\b", clean) if w in WORDS]
    statuses = []
    for pattern, status in (
        (r"\b(disponive\w*|available|free|livre\w*)\b", "AVAILABLE"),
        (r"\b(em uso|ocupad\w*|in use|busy)\b", "IN_USE"),
        (r"\b(manutencao|maintenance)\b", "MAINTENANCE"),
    ):
        if re.search(pattern, text):
            statuses.append(status)
    return {"model": models, "min_memory_gb": memories, "quantity": quantities, "status": statuses}


def validate_intent(intent: ChatIntent, message: str, conversation: Conversation) -> ChatIntent:
    language = language_for(message, conversation.language)
    intent = intent.model_copy(deep=True, update={"language": language})
    future_query = bool(
        re.search(r"\b(quando|when|previsao|forecast|amanha|tomorrow|futur\w*)\b", fold(message))
    )
    if future_query and intent.operation in ("availability", "search"):
        # Dates require inspecting recorded estimates, never a present-quantity check.
        intent.operation = "search"
        intent.reason = "future"
        intent.quantity = None
        intent.status = None
    if intent.operation in ("clarify", "unsupported"):
        return intent
    if intent.reason == "future" and (not future_query or intent.operation != "search"):
        return clarification(language)
    constraints = raw_constraints(message)
    explicit_models = constraints["model"]
    if len({model_key(m) for m in explicit_models}) > 1:
        return clarification(language)
    followup = is_followup(message)
    previous = conversation.intent if followup else None
    inherited = []
    if explicit_models:
        if model_key(intent.model) != model_key(explicit_models[0]):
            return clarification(language)
    elif intent.model is not None:
        if previous is None or model_key(intent.model) != model_key(previous.model):
            return clarification(language)
        inherited.append("model")
    elif previous and previous.model:
        intent.model = previous.model
        inherited.append("model")
    elif followup and previous is None:
        return clarification(language)

    memories = constraints["min_memory_gb"]
    if len(set(memories)) > 1:
        return clarification(language)
    if memories:
        if intent.min_memory_gb != int(memories[0]):
            return clarification(language)
    elif intent.min_memory_gb is not None:
        if previous is None or intent.min_memory_gb != previous.min_memory_gb:
            return clarification(language)
        inherited.append("min_memory_gb")
    elif previous and previous.min_memory_gb is not None:
        intent.min_memory_gb = previous.min_memory_gb
        inherited.append("min_memory_gb")

    quantities = constraints["quantity"]
    if len(set(quantities)) > 1 or (quantities and quantities[0] <= 0):
        return clarification(language)
    if previous and previous.operation == "availability" and quantities and not memories:
        intent.operation = "availability"
    if intent.operation == "availability":
        expected_quantity = (
            quantities[0]
            if quantities
            else (previous.quantity if previous and previous.operation == "availability" else 1)
        )
        if intent.quantity not in (None, expected_quantity):
            return clarification(language)
        intent.quantity = expected_quantity
        if not quantities and previous and previous.quantity is not None:
            inherited.append("quantity")
    elif quantities:
        return clarification(language)
    else:
        # Quantity is not a search/summary/list parameter. A model-proposed default
        # must not turn an unquantified listing into a minimum-quantity request.
        intent.quantity = None

    statuses = constraints["status"]
    if intent.reason == "future":
        statuses = []
        intent.status = None
    if intent.operation == "search":
        if len(statuses) > 1:
            return clarification(language)
        if statuses:
            if intent.status is not None and intent.status != statuses[0]:
                return clarification(language)
            intent.status = statuses[0]
        elif intent.status is not None:
            if previous is None or intent.status != previous.status:
                return clarification(language)
            inherited.append("status")
        elif previous and previous.operation == "search" and previous.status is not None:
            intent.status = previous.status
            inherited.append("status")
    elif intent.operation == "availability":
        if any(s != "AVAILABLE" for s in statuses) or intent.status not in (None, "AVAILABLE"):
            return clarification(language)
        intent.status = None
    elif (
        (intent.operation == "list_models" and statuses)
        or intent.model
        or intent.min_memory_gb is not None
        or explicit_models
        or memories
    ):
        # Unfiltered list/summary tools cannot satisfy explicit device filters.
        return clarification(language)
    intent.inherited_fields = inherited
    return intent


def expected_proposal(intent: ChatIntent) -> ToolProposal:
    name = OPERATIONS[intent.operation]
    arguments = {}
    if intent.operation in ("search", "availability"):
        for field in ("model", "min_memory_gb"):
            value = getattr(intent, field)
            if value is not None:
                arguments[field] = value
        if intent.operation == "search" and intent.status is not None:
            arguments["status"] = intent.status
        if intent.operation == "availability":
            arguments["quantity"] = intent.quantity
    return ToolProposal(tool_name=name, arguments=arguments)


def validate_proposal(proposal: ToolProposal, intent: ChatIntent) -> ToolProposal:
    # Import locally to keep the semantic guard independent of model integration at import time.
    from app.agent.tools import ARGUMENT_SCHEMAS

    expected = expected_proposal(intent)
    if proposal.tool_name != expected.tool_name:
        raise ValueError("Tool does not match intent")
    arguments = ARGUMENT_SCHEMAS[proposal.tool_name].model_validate(proposal.arguments)
    actual = arguments.model_dump(exclude_none=True)
    expected_args = dict(expected.arguments)
    if model_key(actual.get("model")) != model_key(expected_args.get("model")):
        raise ValueError("Model does not match intent")
    actual.pop("model", None)
    expected_args.pop("model", None)
    if actual != expected_args:
        raise ValueError("Arguments do not match intent")
    # Use confirmed spelling, never unchecked model-proposed spelling.
    return expected
