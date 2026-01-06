"""
Scraper Router
==============
API endpoints for triggering and managing job scrapers.

This router provides endpoints to:
- Trigger scraping manually
- Check scraper status
- View scraping results

Endpoints:
    POST /api/v1/scraper/arbeitnow  - Run Arbeitnow scraper
    POST /api/v1/scraper/all        - Run all scrapers

Usage:
    # Trigger Arbeitnow scraper
    curl -X POST http://localhost:8001/api/v1/scraper/arbeitnow

    # Trigger with options
    curl -X POST "http://localhost:8001/api/v1/scraper/arbeitnow?max_pages=3&remote_only=true"

Security Note:
    In production, these endpoints should be protected with API key
    or admin authentication to prevent abuse.
"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel

from db.connection import get_db
from services.scraper_service import ScraperService


# Create router
router = APIRouter()


class ScrapeResultResponse(BaseModel):
    """
    Response model for scraping results.

    Returned by scraper endpoints to show what was fetched and saved.
    """
    source: str
    total_fetched: int
    new_jobs: int
    duplicates: int
    errors: int


class AllScrapersResponse(BaseModel):
    """Response model for running all scrapers."""
    results: list[ScrapeResultResponse]
    total_new_jobs: int


@router.post("/scraper/arbeitnow", response_model=ScrapeResultResponse)
async def run_arbeitnow_scraper(
    max_pages: int = Query(
        default=5,
        ge=1,
        le=20,
        description="Number of pages to fetch (max 20)"
    ),
    remote_only: bool = Query(
        default=False,
        description="Only fetch remote jobs"
    ),
    db: AsyncSession = Depends(get_db),
):
    """
    Run the Arbeitnow job scraper.

    Fetches jobs from Arbeitnow API and saves new ones to the database.
    Existing jobs (by URL) are skipped to avoid duplicates.

    Query Parameters:
    - max_pages: Number of pages to fetch (default 5, max 20)
    - remote_only: If true, only fetch remote positions

    Returns:
    - source: Scraper name ("arbeitnow")
    - total_fetched: Jobs fetched from API
    - new_jobs: New jobs added to database
    - duplicates: Jobs skipped (already exist)
    - errors: Jobs that failed to save

    Example:
        POST /api/v1/scraper/arbeitnow?max_pages=3&remote_only=true
    """
    service = ScraperService(db)
    result = await service.run_arbeitnow_scraper(
        max_pages=max_pages,
        remote_only=remote_only,
    )

    return ScrapeResultResponse(
        source=result.source,
        total_fetched=result.total_fetched,
        new_jobs=result.new_jobs,
        duplicates=result.duplicates,
        errors=result.errors,
    )


@router.post("/scraper/remoteok", response_model=ScrapeResultResponse)
async def run_remoteok_scraper(
    limit: int = Query(
        default=100,
        ge=1,
        le=500,
        description="Maximum number of jobs to fetch"
    ),
    db: AsyncSession = Depends(get_db),
):
    """
    Run the RemoteOK job scraper.

    Fetches US/global remote jobs from RemoteOK API.
    Many jobs include salary information.

    Query Parameters:
    - limit: Maximum jobs to fetch (default 100, max 500)

    Returns:
    - source: Scraper name ("remoteok")
    - total_fetched: Jobs fetched from API
    - new_jobs: New jobs added to database
    - duplicates: Jobs skipped (already exist)
    - errors: Jobs that failed to save

    Example:
        POST /api/v1/scraper/remoteok?limit=200
    """
    service = ScraperService(db)
    result = await service.run_remoteok_scraper(limit=limit)

    return ScrapeResultResponse(
        source=result.source,
        total_fetched=result.total_fetched,
        new_jobs=result.new_jobs,
        duplicates=result.duplicates,
        errors=result.errors,
    )


@router.post("/scraper/all", response_model=AllScrapersResponse)
async def run_all_scrapers(
    arbeitnow_pages: int = Query(
        default=5,
        ge=1,
        le=20,
        description="Pages to fetch from Arbeitnow"
    ),
    remoteok_limit: int = Query(
        default=100,
        ge=1,
        le=500,
        description="Max jobs from RemoteOK"
    ),
    remote_only: bool = Query(
        default=False,
        description="Only fetch remote jobs"
    ),
    db: AsyncSession = Depends(get_db),
):
    """
    Run all configured job scrapers.

    Currently runs:
    - Arbeitnow scraper (European/remote jobs)
    - RemoteOK scraper (US/global remote jobs)

    Query Parameters:
    - arbeitnow_pages: Pages to fetch from Arbeitnow (default 5)
    - remoteok_limit: Max jobs from RemoteOK (default 100)
    - remote_only: If true, only fetch remote positions

    Returns:
    - results: List of results per scraper
    - total_new_jobs: Sum of all new jobs added

    Example:
        POST /api/v1/scraper/all?arbeitnow_pages=10&remoteok_limit=200
    """
    service = ScraperService(db)
    results = await service.run_all_scrapers(
        arbeitnow_pages=arbeitnow_pages,
        remoteok_limit=remoteok_limit,
        remote_only=remote_only,
    )

    response_results = [
        ScrapeResultResponse(
            source=r.source,
            total_fetched=r.total_fetched,
            new_jobs=r.new_jobs,
            duplicates=r.duplicates,
            errors=r.errors,
        )
        for r in results
    ]

    total_new = sum(r.new_jobs for r in results)

    return AllScrapersResponse(
        results=response_results,
        total_new_jobs=total_new,
    )
