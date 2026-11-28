from alembic import context
from app.core.config import Settings
from app.db.models import Base
from app.db.session import build_engine
from app.db.vector import Vector

config = context.config
url = config.attributes.get("database_url") or Settings().database_url.get_secret_value()

if context.is_offline_mode():
    context.configure(url=url, target_metadata=Base.metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    engine = build_engine(url)
    engine.dialect.ischema_names = {**engine.dialect.ischema_names, "vector": Vector}
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=Base.metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()
