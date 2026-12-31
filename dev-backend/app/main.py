from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.db import dispose_engine
from app.core.errors import register_exception_handlers
from app.core.logging import configure_logging
from app.core.metrics import metrics_middleware
from app.modules.admin.router import router as admin_router
from app.modules.alarms.router import router as alarms_router
from app.modules.assets.router import router as assets_router
from app.modules.auth.router import router as auth_router
from app.modules.auth.router import well_known_router
from app.modules.cameras.router import router as cameras_router
from app.modules.control.router import router as control_router
from app.modules.events.router import router as events_router
from app.modules.health.router import router as health_router
from app.modules.services.router import router as services_router
from app.modules.solar.router import router as solar_router
from app.modules.telemetry.router import router as telemetry_router
from app.modules.ws.router import router as ws_router


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Manage application startup and shutdown lifecycle."""
    settings = get_settings()
    configure_logging(settings.log_level)
    yield
    await dispose_engine()


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.middleware("http")(metrics_middleware)

    register_exception_handlers(app)

    # Operational endpoints without /api/v1 prefix
    app.include_router(health_router)
    app.include_router(well_known_router)

    # Versioned API router
    api_v1 = APIRouter(prefix="/api/v1")
    api_v1.include_router(auth_router)
    api_v1.include_router(admin_router)
    api_v1.include_router(assets_router)
    api_v1.include_router(telemetry_router)
    api_v1.include_router(solar_router)
    api_v1.include_router(control_router)
    api_v1.include_router(alarms_router)
    api_v1.include_router(events_router)
    api_v1.include_router(cameras_router)
    api_v1.include_router(services_router)
    api_v1.include_router(ws_router)
    app.include_router(api_v1)

    return app


app = create_app()
