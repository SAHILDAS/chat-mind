from alembic import context

from app.database import database_url, make_engine
from app.models import Base


def run_migrations():
    supplied_url = context.config.attributes.get("database_url", database_url())
    options = {"target_metadata": Base.metadata, "compare_type": True}
    if context.is_offline_mode():
        context.configure(url=supplied_url, literal_binds=True, **options)
        with context.begin_transaction():
            context.run_migrations()
        return

    engine = make_engine(supplied_url)
    try:
        with engine.connect() as connection:
            context.configure(connection=connection, **options)
            with context.begin_transaction():
                context.run_migrations()
    finally:
        engine.dispose()


run_migrations()
