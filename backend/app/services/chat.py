import asyncio
from time import perf_counter
from typing import Literal

from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError

from app.agent.rendering import render
from app.agent.technical_intent import TechnicalIntent, technical_intent
from app.agent.validation import clarification, preflight, validate_intent, validate_proposal
from app.core.config import Settings
from app.core.errors import ChatError
from app.schemas.chat import ChatIntent, ChatRequest, ChatResponse, DevicesEvidence, UnknownEvidence
from app.schemas.telemetry import RunRecord
from app.services.knowledge import KnowledgeService
from app.services.sessions import Conversation, SessionStore
from app.services.technical_chat import clarify, technical_answer
from app.services.telemetry import NullTelemetry, finish, persist_safely, span


class ChatService:
    def __init__(
        self,
        settings: Settings,
        model,
        executor,
        telemetry_sink=None,
        knowledge: KnowledgeService | None = None,
    ):
        self.settings = settings
        self.model = model
        self.executor = executor
        self.knowledge = knowledge
        self.sessions = SessionStore(settings)
        self.busy = False
        self.telemetry_sink = telemetry_sink if telemetry_sink is not None else NullTelemetry()

    async def run(
        self, payload: ChatRequest, *, origin: Literal["interactive", "evaluation"] = "interactive"
    ) -> ChatResponse:
        trace = RunRecord(
            session_id=payload.session_id, model=self.settings.llm_model, origin=origin
        )
        start = perf_counter()
        try:
            response = await self._run(payload, trace)
            trace.session_id = response.session_id
            trace.outcome = response.status
            return response
        except ChatError as exc:
            trace.status, trace.error_code = "error", exc.code
            exc.run_id = trace.run_id
            if trace.session_id is not None:
                exc.session_id = trace.session_id
            raise
        except asyncio.CancelledError:
            trace.status, trace.error_code = "cancelled", "request_cancelled"
            raise
        except Exception:
            trace.status, trace.error_code = "error", "internal_error"
            raise
        finally:
            finish(trace, start)
            # Short synchronous write in a worker; metadata failure never masks the result.
            await asyncio.to_thread(persist_safely, self.telemetry_sink, trace)

    async def _run(self, payload: ChatRequest, trace: RunRecord) -> ChatResponse:
        if len(payload.message) > self.settings.chat_max_message_chars:
            raise ChatError("invalid_request", "Message exceeds the configured limit.", 422)
        run_id = trace.run_id
        conversation = self.sessions.get(payload.session_id)
        trace.session_id = conversation.id
        is_new = payload.session_id is None
        if conversation.lock.locked():
            raise ChatError("session_busy", "Another request is active in this conversation.", 409)
        if self.busy:
            self.sessions.discard_new(conversation, is_new)
            raise ChatError("inference_busy", "The assistant is busy. Try again shortly.", 429, 2)
        await conversation.lock.acquire()
        self.busy = True
        try:
            async with asyncio.timeout(self.settings.chat_timeout_seconds) as budget:
                rag = self.settings.rag_enabled and self.knowledge is not None
                intent = preflight(payload.message, conversation, allow_technical=rag)
                technical = (
                    technical_intent(payload.message, conversation)
                    if rag and (intent is None or intent.operation != "unsupported")
                    else None
                )
                if technical is not None:
                    deadline = budget.when()
                    assert deadline is not None
                    answer, status, evidence_list = await self._technical_turn(
                        technical, payload.message, trace, deadline
                    )
                    intent = clarification(technical.language)
                else:
                    if intent is None:
                        intent = await self._interpret(payload.message, conversation, trace)
                    evidence = await self._inventory_evidence(intent, trace)
                    if evidence is None and intent.operation not in ("clarify", "unsupported"):
                        intent = clarification(intent.language)
                    answer, status = render(intent, evidence, technical_enabled=rag)
                    evidence_list = [evidence] if evidence is not None else []
                response = ChatResponse(
                    answer=answer,
                    status=status,
                    session_id=conversation.id,
                    run_id=run_id,
                    evidence=evidence_list,
                )
                # Commit only after a complete successful response, with no intervening await.
                self.sessions.commit(conversation, payload.message, answer, intent)
                return response
        except TimeoutError as exc:
            error = ChatError("chat_timeout", "The interaction exceeded its deadline.", 504)
            error.session_id, error.run_id = conversation.id, run_id
            raise error from exc
        except SQLAlchemyError as exc:
            error = ChatError("database_unavailable", "The inventory database is unavailable.", 503)
            error.session_id, error.run_id = conversation.id, run_id
            raise error from exc
        except ChatError as exc:
            exc.session_id, exc.run_id = conversation.id, run_id
            raise
        finally:
            self.busy = False
            conversation.lock.release()
            self.sessions.discard_new(conversation, is_new)

    async def _interpret(self, message: str, conversation: Conversation, trace: RunRecord):
        context = {
            "language": conversation.language,
            "last_intent": conversation.intent.model_dump(mode="json")
            if conversation.intent
            else None,
        }
        with span(trace.llm_calls, "interpretation"):
            return validate_intent(
                await self.model.interpret(message, context), message, conversation
            )

    async def _inventory_evidence(self, intent: ChatIntent, trace: RunRecord):
        if intent.operation in ("clarify", "unsupported"):
            return None
        for attempt in range(self.settings.chat_max_model_calls - 1):
            try:
                with span(trace.llm_calls, "correction" if attempt else "selection"):
                    proposed = await self.model.select(intent, correction=attempt > 0)
                    proposal = validate_proposal(proposed, intent)
                break
            except (ValueError, ValidationError, KeyError):
                continue
        else:
            return None
        if self.settings.max_tool_calls < 1:
            raise ChatError("tool_limit", "Tool execution limit reached.", 503)
        with span(trace.tool_calls, proposal.tool_name, arguments=proposal.arguments) as call:
            evidence = await asyncio.to_thread(self.executor.execute, proposal)
            data = evidence.data.model_dump(mode="json")
            call.evidence_ids = data.get("eligible_identifiers", [])
            if "devices" in data:
                call.evidence_ids = [item["identifier"] for item in data["devices"]]
        return evidence

    async def _technical_turn(
        self, intent: TechnicalIntent, question: str, trace: RunRecord, deadline: float
    ):
        if intent.clarification:
            status = (
                "no_data"
                if intent.clarification == "unverified_workload"
                else "needs_clarification"
            )
            return clarify(intent), status, []
        inventory = None
        if intent.inventory is not None:
            inventory = await self._inventory_evidence(intent.inventory, trace)
            if not isinstance(inventory, (DevicesEvidence, UnknownEvidence)):
                return clarify(intent), "needs_clarification", []
            if self.settings.max_tool_calls < 2:
                answer, status = render(intent.inventory, inventory)
                note = (
                    "Technical sources are unavailable for this turn."
                    if intent.language == "en"
                    else "As fontes técnicas estão indisponíveis nesta consulta."
                )
                return f"{answer}\n\n{note}", status, [inventory]

        assert self.knowledge is not None
        # Keep inference admission and the request's end-to-end budget.
        end = min(deadline - 0.1, asyncio.get_running_loop().time() + 55)
        return await technical_answer(
            self.knowledge, self.model, intent, question, trace, inventory, end
        )
