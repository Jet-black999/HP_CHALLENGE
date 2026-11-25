import asyncio
import time
from collections import deque
from dataclasses import dataclass, field
from uuid import UUID, uuid4

from app.core.config import Settings
from app.core.errors import ChatError
from app.schemas.chat import ChatIntent


@dataclass
class Conversation:
    id: UUID = field(default_factory=uuid4)
    touched_at: float = field(default_factory=time.monotonic)
    language: str = "pt"
    intent: ChatIntent | None = None
    turns: deque[tuple[str, str]] = field(default_factory=deque)
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)


class SessionStore:
    """Application-local state; one worker is required for session continuity."""

    def __init__(self, settings: Settings, clock=time.monotonic):
        self.settings = settings
        self.clock = clock
        self.sessions: dict[UUID, Conversation] = {}

    def get(self, session_id: UUID | None) -> Conversation:
        now = self.clock()
        expired = [
            key
            for key, item in self.sessions.items()
            if not item.lock.locked()
            and now - item.touched_at >= self.settings.chat_session_ttl_seconds
        ]
        was_expired = session_id in expired
        for key in expired:
            del self.sessions[key]
        if session_id is not None:
            item = self.sessions.get(session_id)
            if item is None:
                raise ChatError(
                    "session_expired" if was_expired else "session_unknown",
                    "Start a new conversation without session_id.",
                    409,
                )
            return item
        if len(self.sessions) >= self.settings.chat_max_sessions:
            raise ChatError(
                "session_capacity", "Conversation capacity reached. Try later.", 429, 30
            )
        item = Conversation(touched_at=now)
        self.sessions[item.id] = item
        return item

    def commit(self, item: Conversation, message: str, answer: str, intent: ChatIntent) -> None:
        item.language = intent.language
        # Only confirmed inventory queries establish reusable filters.
        if intent.operation not in ("clarify", "unsupported"):
            item.intent = intent.model_copy(deep=True)
        item.turns.append((message, answer))
        while len(item.turns) > self.settings.chat_history_max_turns or (
            item.turns
            and sum(len(a) + len(b) for a, b in item.turns) > self.settings.chat_history_max_chars
        ):
            item.turns.popleft()
        item.touched_at = self.clock()

    def discard_new(self, item: Conversation, is_new: bool) -> None:
        if is_new and not item.turns:
            self.sessions.pop(item.id, None)
