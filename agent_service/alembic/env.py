# Alembic environment for agent_service. Alembic imports this file on every command
# (upgrade, downgrade, revision --autogenerate) and then runs the migrations it defines.
# DATABASE_URL is built from env vars in app/db.py, so the DSN stays out of alembic.ini.
from app.db import DATABASE_URL
# Importing app.models is not only about the classes: each model registers its table on Base.metadata.
# Autogenerate compares that metadata with the live DB, so the models must be imported before the comparison.
from app.models import Base

import asyncio
from logging.config import fileConfig

from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import create_async_engine

from alembic import context

# this is the Alembic Config object, which provides
# access to the values within the .ini file in use.
config = context.config

# Interpret the config file for Python logging.
# This line sets up loggers basically.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# add your model's MetaData object here
# for 'autogenerate' support
# from myapp import mymodel
# target_metadata = mymodel.Base.metadata
# target_metadata = None

target_metadata = Base.metadata

# other values from the config, defined by the needs of env.py,
# can be acquired:
# my_important_option = config.get_main_option("my_important_option")
# ... etc.


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode.

    This configures the context with just a URL
    and not an Engine, though an Engine is acceptable
    here as well.  By skipping the Engine creation
    we don't even need a DBAPI to be available.

    Calls to context.execute() here emit the given string to the
    script output.

    """
    url = DATABASE_URL.render_as_string(hide_password=False)
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    # Synchronous function executed inside the async connection via connection.run_sync (see run_async_migrations).
    # begin_transaction() wraps all pending migrations in one transaction, so a failing step rolls back the whole run.
    context.configure(connection=connection, target_metadata=target_metadata)

    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    """In this scenario we need to create an Engine
    and associate a connection with the context.

    """

    # NullPool opens a fresh connection and closes it right after use. A migration run is short and single-shot,
    # so a long-lived pool would only leave idle connections behind.
    connectable = create_async_engine(
        DATABASE_URL,
        poolclass=pool.NullPool,
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""

    # Alembic's CLI is synchronous, but the asyncpg driver needs an event loop.
    # asyncio.run creates a loop, runs the coroutine to completion, and closes the loop.
    asyncio.run(run_async_migrations())


# is_offline_mode() is True only when Alembic is run with --sql. Otherwise migrations run against the live DB.
if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
