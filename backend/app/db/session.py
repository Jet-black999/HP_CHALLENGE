from collections.abc import Generator

from fastapi import Request
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session


def build_engine(url: str) -> Engine:
    return create_engine(
        url,
        pool_pre_ping=True,
        isolation_level="REPEATABLE READ",
        connect_args={"connect_timeout": 3, "options": "-c statement_timeout=5000"},
        hide_parameters=True,
    )


def get_session(request: Request) -> Generator[Session, None, None]:
    # Every API transaction is read-only; migrations/fixture commands use separate sessions.
    with Session(request.app.state.engine) as session:
        session.execute(text("SET TRANSACTION READ ONLY"))
        yield session
