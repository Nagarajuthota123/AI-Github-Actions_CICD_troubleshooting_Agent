from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger

from app.api.github import router as github_router
from app.api.health import router as health_router
from app.api.history import router as history_router
from app.api.investigation import router as investigation_router
from app.api.llm_settings import router as llm_settings_router
from app.api.security import router as security_router
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.core.security import get_credential_manager
from app.database.session import init_db


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Handle application startup and shutdown logging."""
    settings = get_settings()
    logger.info("Starting {} backend service", settings.app_name)
    for warning in get_credential_manager().validate_startup_configuration():
        logger.warning("Security config check: {}", warning)
    init_db()
    yield
    logger.info("Shutting down {} backend service", settings.app_name)


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(
        title="AI CI/CD Troubleshooting Agent API",
        description="Backend API foundation for investigating GitHub Actions CI/CD failures.",
        version="0.1.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health_router)
    app.include_router(github_router)
    app.include_router(investigation_router)
    app.include_router(history_router)
    app.include_router(llm_settings_router)
    app.include_router(security_router)
    return app


app = create_app()
