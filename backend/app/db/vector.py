from sqlalchemy import cast
from sqlalchemy.types import UserDefinedType

EMBEDDING_DIMENSION = 1024


class Vector(UserDefinedType):
    """Minimal pgvector mapping for writes and distance queries using bound parameters."""

    cache_ok = True

    def __init__(self, dimensions: int | str = EMBEDDING_DIMENSION):
        # PostgreSQL reflection passes the dimension as text.
        self.dimensions = int(dimensions)

    def get_col_spec(self, **kwargs):
        return f"vector({self.dimensions})"

    def bind_processor(self, dialect):
        def bind(value):
            if value is None:
                return None
            return "[" + ",".join(str(component) for component in value) + "]"

        return bind

    def bind_expression(self, bindvalue):
        return cast(bindvalue, self)
