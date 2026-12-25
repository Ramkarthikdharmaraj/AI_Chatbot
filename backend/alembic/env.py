"""Load the database URL from the environment without logging credentials."""

import os
from pathlib import Path

from alembic import context
from dotenv import dotenv_values
from sqlalchemy import create_engine, pool
from sqlalchemy.engine import make_url

from app.db import Base
import app.models  # noqa: F401 - register all models


backend_dir = Path(__file__).resolve().parents[1]
database_url = os.environ.get("DATABASE_URL") or dotenv_values(backend_dir / ".env").get("DATABASE_URL")
if not database_url:
    raise RuntimeError("Set DATABASE_URL in backend/.env before running migrations")
if make_url(database_url).drivername != "postgresql+psycopg":
    raise RuntimeError("Migrations require a postgresql+psycopg DATABASE_URL")

target_metadata = Base.metadata


def run_migrations_offline():
    context.configure(url=database_url, target_metadata=target_metadata, literal_binds=True,
                      dialect_opts={"paramstyle": "named"})
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online():
    engine = create_engine(database_url, poolclass=pool.NullPool, connect_args={"connect_timeout": 5})
    try:
        with engine.connect() as connection:
            context.configure(connection=connection, target_metadata=target_metadata,
                              compare_type=True, compare_server_default=False)
            with context.begin_transaction():
                context.run_migrations()
    finally:
        engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
