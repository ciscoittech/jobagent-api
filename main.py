"""
JobAgent API
============
FastAPI application for job aggregation and search.

This is the main entry point for the Jobs API service.
It sets up:
- FastAPI application with lifespan management
- CORS middleware for frontend access
- All API routers

Startup/Shutdown:
- On startup: Database connection initialized, tables created
- On shutdown: Database connection closed

API Documentation:
- Swagger UI: http://localhost:8001/docs
- ReDoc: http://localhost:8001/redoc

Running the server:
    uvicorn main:app --reload --port 8001
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from config import get_settings
from routers import chat, health, agents, content, evaluate, jobs, scraper, telegram
from db.connection import init_db, close_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Lifespan context manager for startup/shutdown events.

    Startup:
    - Initialize database connection
    - Create tables if they don't exist

    Shutdown:
    - Close database connection
    """
    # Startup
    await init_db()
    yield
    # Shutdown
    await close_db()


settings = get_settings()

app = FastAPI(
    title="JobAgent API",
    description="Job aggregation and search API with Telegram bot integration",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS for Next.js frontend - configured via CORS_ORIGINS env var
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routers
# Health check - no prefix, accessible at /health
app.include_router(health.router, tags=["health"])

# Jobs API - main functionality for job aggregation
app.include_router(jobs.router, prefix="/api/v1", tags=["jobs"])

# Scraper API - trigger job scraping from external sources
app.include_router(scraper.router, prefix="/api/v1", tags=["scraper"])

# Telegram Bot - webhook and management endpoints
app.include_router(telegram.router, prefix="/api/v1", tags=["telegram"])

# Legacy routers (from TheBackend template)
app.include_router(chat.router, prefix="/api/v1", tags=["chat"])
app.include_router(agents.router, prefix="/api/v1", tags=["agents"])
app.include_router(content.router, prefix="/api/v1", tags=["content"])
app.include_router(evaluate.router, prefix="/api/v1", tags=["evaluate"])


if __name__ == "__main__":
    import uvicorn
    settings = get_settings()
    uvicorn.run("main:app", host="0.0.0.0", port=settings.port, reload=settings.debug)
