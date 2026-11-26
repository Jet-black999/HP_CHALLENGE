from collections.abc import Generator

from fastapi import Request
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session


def build_engine(url: str, *, statement_timeout_ms: int = 5000) -> Engine:
    return create_engine(
        url,
        pool_pre_ping=True,
        pool_timeout=3,
        isolation_level="REPEATABLE READ",
        connect_args={
            "connect_timeout": 3,
            # Bound stale TCP connections when a container disappears without a FIN.
            "keepalives": 1,
            "keepalives_idle": 2,
            "keepalives_interval": 1,
            "keepalives_count": 2,
            "tcp_user_timeout": 3000,
            "options": f"-c statement_timeout={statement_timeout_ms}",
        },
        hide_parameters=True,
    )


def get_session(request: Request) -> Generator[Session, None, None]:
    # Inventory API transactions are read-only; telemetry/migrations use separate sessions.
    with Session(request.app.state.engine) as session:
        session.execute(text("SET TRANSACTION READ ONLY"))
        yield session
