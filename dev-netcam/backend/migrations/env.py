import asyncio

from alembic import context
from sqlalchemy import text

from app.db import db_schema, engine
from app.models import Base


def run(connection):
    # Own version table, so an existing database with other Alembic apps is not disturbed.
    context.configure(connection=connection, target_metadata=Base.metadata,
                      version_table="surv_alembic_version")
    with context.begin_transaction():
        context.run_migrations()


async def main():
    async with engine.connect() as connection:
        if db_schema:
            await connection.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{db_schema}"'))
            await connection.execute(text(f'SET search_path TO "{db_schema}"'))
            await connection.commit()
        await connection.run_sync(run)
    await engine.dispose()


asyncio.run(main())
