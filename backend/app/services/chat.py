import asyncio
from uuid import uuid4

from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError

from app.agent.rendering import render
from app.agent.validation import clarification, preflight, validate_intent, validate_proposal
from app.core.config import Settings
from app.core.errors import ChatError
from app.schemas.chat import ChatRequest, ChatResponse
from app.services.sessions import SessionStore


class ChatService:
    def __init__(self, settings: Settings, model, executor):
        self.settings = settings
        self.model = model
        self.executor = executor
        self.sessions = SessionStore(settings)
        self.busy = False

    async def run(self, payload: ChatRequest) -> ChatResponse:
        if len(payload.message) > self.settings.chat_max_message_chars:
            raise ChatError("invalid_request", "Message exceeds the configured limit.", 422)
        run_id = uuid4()
        conversation = self.sessions.get(payload.session_id)
        is_new = payload.session_id is None
        if conversation.lock.locked():
            raise ChatError("session_busy", "Another request is active in this conversation.", 409)
        if self.busy:
            self.sessions.discard_new(conversation, is_new)
            raise ChatError("inference_busy", "The assistant is busy. Try again shortly.", 429, 2)
        await conversation.lock.acquire()
        self.busy = True
        try:
            async with asyncio.timeout(self.settings.chat_timeout_seconds):
                intent = preflight(payload.message, conversation)
                if intent is None:
                    context = {
                        "language": conversation.language,
                        "last_intent": conversation.intent.model_dump(mode="json")
                        if conversation.intent
                        else None,
                    }
                    intent = validate_intent(
                        await self.model.interpret(payload.message, context),
                        payload.message,
                        conversation,
                    )
                evidence = None
                if intent.operation not in ("clarify", "unsupported"):
                    proposal = None
                    # Interpretation consumes one model call; remaining calls are selection/repair.
                    for attempt in range(self.settings.chat_max_model_calls - 1):
                        try:
                            proposed = await self.model.select(intent, correction=attempt > 0)
                            proposal = validate_proposal(proposed, intent)
                            break
                        except (ValueError, ValidationError, KeyError):
                            continue
                    if proposal is None:
                        intent = clarification(intent.language)
                    else:
                        # One executed tool per interaction is sufficient for current intents.
                        if self.settings.max_tool_calls < 1:
                            raise ChatError("tool_limit", "Tool execution limit reached.", 503)
                        evidence = await asyncio.to_thread(self.executor.execute, proposal)
                answer, status = render(intent, evidence)
                response = ChatResponse(
                    answer=answer,
                    status=status,
                    session_id=conversation.id,
                    run_id=run_id,
                    evidence=[evidence] if evidence else [],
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
