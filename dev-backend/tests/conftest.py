from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.db import dispose_engine
from app.main import create_app


@pytest.fixture
async def client() -> AsyncIterator[AsyncClient]:
    """Yield an async HTTPX test client against the FastAPI app."""
    app = create_app()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac
    await dispose_engine()
