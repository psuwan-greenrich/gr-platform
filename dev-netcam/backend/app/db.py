import re

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from .config import settings

SCHEMA_RE = re.compile(r"^[a-zA-Z_][a-zA-Z0-9_]*$")


def valid_schema(name: str) -> str:
    schema = name.strip()
    if schema and not SCHEMA_RE.match(schema):
        raise ValueError(f"Invalid db_schema: {name!r}")
    return schema


db_schema = valid_schema(settings.db_schema)
connect_args = {"server_settings": {"search_path": db_schema}} if db_schema else {}

engine = create_async_engine(settings.database_url, pool_pre_ping=True, connect_args=connect_args)
Session = async_sessionmaker(engine, expire_on_commit=False)


async def get_db():
    async with Session() as session:
        yield session
