"""
Scraper Service
===============
Orchestrates job scraping from external sources.

This service coordinates:
1. Fetching jobs from scrapers (Arbeitnow, etc.)
2. Deduplicating jobs (don't re-add existing jobs)
3. Saving new jobs to database
4. Reporting scraping statistics

Why a separate service?
- Scrapers just fetch and transform data
- Service handles database operations and deduplication
- Can be called from API endpoint or scheduled task

Usage:
    from services.scraper_service import ScraperService
    from scrapers import ArbeitnowScraper

    service = ScraperService(db)
    stats = await service.run_arbeitnow_scraper(max_pages=5)
    print(f"Added {stats['new_jobs']} new jobs")

Deduplication Strategy:
- Use job URL as unique identifier
- Check if URL already exists before inserting
- This prevents duplicate entries when scraping same source multiple times
"""

from dataclasses import dataclass
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models.job import Job
from schemas.job import JobCreate
from scrapers.arbeitnow import ArbeitnowScraper
from scrapers.remoteok import RemoteOKScraper


@dataclass
class ScrapeResult:
    """
    Result of a scraping operation.

    Attributes:
        source: Name of the scraper that ran
        total_fetched: Number of jobs fetched from API
        new_jobs: Number of new jobs added to database
        duplicates: Number of jobs skipped (already exist)
        errors: Number of jobs that failed to save
    """
    source: str
    total_fetched: int
    new_jobs: int
    duplicates: int
    errors: int

    def to_dict(self) -> dict:
        """Convert to dictionary for API response."""
        return {
            "source": self.source,
            "total_fetched": self.total_fetched,
            "new_jobs": self.new_jobs,
            "duplicates": self.duplicates,
            "errors": self.errors,
        }


class ScraperService:
    """
    Service for orchestrating job scraping operations.

    This service handles:
    - Running scrapers to fetch jobs
    - Deduplicating against existing jobs
    - Saving new jobs to database
    - Tracking statistics

    Attributes:
        db: SQLAlchemy async session for database operations
    """

    def __init__(self, db: AsyncSession):
        """
        Initialize scraper service with database session.

        Args:
            db: SQLAlchemy AsyncSession from dependency injection
        """
        self.db = db

    async def run_arbeitnow_scraper(
        self,
        max_pages: int = 5,
        remote_only: bool = False,
    ) -> ScrapeResult:
        """
        Run the Arbeitnow scraper and save new jobs.

        This method:
        1. Fetches jobs from Arbeitnow API
        2. Checks each job URL for duplicates
        3. Saves new jobs to database
        4. Returns statistics

        Args:
            max_pages: Number of pages to fetch (default 5)
            remote_only: If True, only fetch remote jobs

        Returns:
            ScrapeResult with statistics about the scrape

        Example:
            service = ScraperService(db)
            result = await service.run_arbeitnow_scraper(max_pages=3)
            print(f"Added {result.new_jobs} new jobs from Arbeitnow")
        """
        scraper = ArbeitnowScraper()

        # Fetch jobs from API
        jobs = await scraper.fetch_all_jobs(max_pages=max_pages, remote_only=remote_only)

        # Save jobs and track stats
        return await self._save_jobs(jobs, source="arbeitnow")

    async def run_remoteok_scraper(
        self,
        limit: int = 100,
    ) -> ScrapeResult:
        """
        Run the RemoteOK scraper and save new jobs.

        RemoteOK provides US/global remote jobs with good salary data.
        API returns all jobs in single response (no pagination).

        Args:
            limit: Maximum number of jobs to fetch (default 100)

        Returns:
            ScrapeResult with statistics about the scrape
        """
        scraper = RemoteOKScraper()
        jobs = await scraper.fetch_jobs(limit=limit)
        return await self._save_jobs(jobs, source="remoteok")

    async def _save_jobs(self, jobs: list[JobCreate], source: str) -> ScrapeResult:
        """
        Save jobs to database with deduplication.

        For each job:
        1. Check if URL already exists in database
        2. If not, create new job record
        3. Track statistics

        Args:
            jobs: List of JobCreate objects to save
            source: Source name for reporting

        Returns:
            ScrapeResult with save statistics
        """
        new_jobs = 0
        duplicates = 0
        errors = 0

        for job_data in jobs:
            try:
                # Check for duplicate by URL
                exists = await self._job_url_exists(job_data.url)

                if exists:
                    duplicates += 1
                    continue

                # Create new job
                job = Job(**job_data.model_dump())
                self.db.add(job)
                await self.db.commit()
                new_jobs += 1

            except Exception as e:
                # Log error and continue with next job
                print(f"Error saving job: {e}")
                errors += 1
                await self.db.rollback()

        return ScrapeResult(
            source=source,
            total_fetched=len(jobs),
            new_jobs=new_jobs,
            duplicates=duplicates,
            errors=errors,
        )

    async def _job_url_exists(self, url: str) -> bool:
        """
        Check if a job with this URL already exists.

        Uses URL as unique identifier since:
        - Same job from same source will have same URL
        - Prevents duplicate entries from repeated scrapes

        Args:
            url: Job posting URL to check

        Returns:
            True if job with this URL exists, False otherwise
        """
        result = await self.db.execute(
            select(Job.id).where(Job.url == url).limit(1)
        )
        return result.scalar_one_or_none() is not None

    async def run_all_scrapers(
        self,
        arbeitnow_pages: int = 5,
        remoteok_limit: int = 100,
        remote_only: bool = False,
    ) -> list[ScrapeResult]:
        """
        Run all configured scrapers.

        Convenience method to run all scrapers in sequence.

        Args:
            arbeitnow_pages: Pages to fetch from Arbeitnow
            remoteok_limit: Max jobs to fetch from RemoteOK
            remote_only: If True, only fetch remote jobs (Arbeitnow only)

        Returns:
            List of ScrapeResult, one per scraper

        Example:
            service = ScraperService(db)
            results = await service.run_all_scrapers()
            total_new = sum(r.new_jobs for r in results)
            print(f"Added {total_new} new jobs total")
        """
        results: list[ScrapeResult] = []

        # Run Arbeitnow scraper (European/remote jobs)
        result = await self.run_arbeitnow_scraper(
            max_pages=arbeitnow_pages,
            remote_only=remote_only,
        )
        results.append(result)

        # Run RemoteOK scraper (US/global remote jobs)
        result = await self.run_remoteok_scraper(limit=remoteok_limit)
        results.append(result)

        return results
