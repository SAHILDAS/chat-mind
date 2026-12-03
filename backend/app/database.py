"""Database configuration shared by the runtime and migrations."""

import os

from sqlalchemy import create_engine, event
from sqlalchemy.engine import URL


def database_url() -> str:
    if url := os.getenv("CHATMIND_DATABASE_URL"):
        return url
    if host := os.getenv("CHATMIND_DB_HOST"):
        return URL.create(
            "postgresql+psycopg",
            host=host,
            database="chatmind",
            username="chatmind",
            password=os.environ["CHATMIND_DB_PASSWORD"],
        ).render_as_string(hide_password=False)
    return "sqlite:///./chatmind.db"


def make_engine(url: str):
    engine = create_engine(url, pool_pre_ping=True)
    if engine.dialect.name == "sqlite":

        @event.listens_for(engine, "connect")
        def enable_foreign_keys(connection, _record):
            connection.execute("PRAGMA foreign_keys=ON")

    return engine
