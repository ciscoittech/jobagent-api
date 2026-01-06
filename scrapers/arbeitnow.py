"""
Arbeitnow Job Scraper
=====================
Fetches job listings from the Arbeitnow API.

Arbeitnow is a job board focused on European jobs and remote positions.
Their API aggregates jobs from multiple Applicant Tracking Systems:
- Greenhouse, SmartRecruiters, Join.com, Team Tailor, Recruitee, Comeet

API Details:
    Base URL: https://www.arbeitnow.com/api/job-board-api
    Auth: None required (free public API)
    Rate Limit: Not documented, be respectful

Query Parameters:
    - page: Page number for pagination (default: 1)
    - remote: Filter for remote jobs only (true/false)
    - visa_sponsorship: Filter for visa sponsorship jobs (true/false)

Response Format:
    {
        "data": [
            {
                "slug": "job-url-slug",
                "company_name": "Company Name",
                "title": "Job Title",
                "description": "HTML job description",
                "remote": true,
                "url": "https://...",
                "tags": ["Remote", "Python"],
                "job_types": ["full-time"],
                "location": "Berlin, Germany",
                "created_at": 1704067200  # Unix timestamp
            }
        ],
        "links": { "next": "...", "prev": "..." },
        "meta": { "current_page": 1, "last_page": 10 }
    }

Usage:
    from scrapers import ArbeitnowScraper

    scraper = ArbeitnowScraper()

    # Fetch first page of all jobs
    jobs = await scraper.fetch_jobs()

    # Fetch remote jobs only
    jobs = await scraper.fetch_jobs(remote_only=True)

    # Fetch multiple pages
    all_jobs = await scraper.fetch_all_jobs(max_pages=5)

Dependencies:
    - httpx: Async HTTP client
    - schemas.job.JobCreate: Target schema for job data
"""

import httpx
from datetime import datetime
from typing import Any

from schemas.job import JobCreate


class ArbeitnowScraper:
    """
    Scraper for Arbeitnow job board API.

    This class fetches jobs from Arbeitnow and transforms them
    into our internal JobCreate schema for storage.

    Attributes:
        base_url: Arbeitnow API endpoint
        source_name: Identifier for jobs from this source
        timeout: HTTP request timeout in seconds
    """

    # API endpoint - no auth required
    BASE_URL = "https://www.arbeitnow.com/api/job-board-api"

    # Source identifier for tracking where jobs came from
    SOURCE_NAME = "arbeitnow"

    # HTTP timeout (Arbeitnow can be slow sometimes)
    TIMEOUT = 30

    def __init__(self):
        """Initialize the Arbeitnow scraper."""
        pass

    async def fetch_jobs(
        self,
        page: int = 1,
        remote_only: bool = False,
        visa_sponsorship: bool | None = None,
    ) -> list[JobCreate]:
        """
        Fetch a single page of jobs from Arbeitnow.

        This method:
        1. Makes HTTP request to Arbeitnow API
        2. Parses JSON response
        3. Transforms each job to JobCreate schema
        4. Returns list of JobCreate objects

        Args:
            page: Page number (1-indexed)
            remote_only: If True, only fetch remote jobs
            visa_sponsorship: If True, only fetch visa sponsorship jobs

        Returns:
            List of JobCreate objects ready for database insertion

        Raises:
            httpx.HTTPError: If API request fails

        Example:
            scraper = ArbeitnowScraper()
            jobs = await scraper.fetch_jobs(page=1, remote_only=True)
            print(f"Fetched {len(jobs)} remote jobs")
        """
        # Build query parameters
        params: dict[str, Any] = {"page": page}

        if remote_only:
            params["remote"] = "true"

        if visa_sponsorship is not None:
            params["visa_sponsorship"] = "true" if visa_sponsorship else "false"

        # Make async HTTP request
        async with httpx.AsyncClient(timeout=self.TIMEOUT) as client:
            response = await client.get(self.BASE_URL, params=params)
            response.raise_for_status()  # Raise exception for 4xx/5xx
            data = response.json()

        # Transform each job to our schema
        jobs: list[JobCreate] = []
        for raw_job in data.get("data", []):
            job = self._transform_job(raw_job)
            if job:  # Skip if transformation failed
                jobs.append(job)

        return jobs

    async def fetch_all_jobs(
        self,
        max_pages: int = 5,
        remote_only: bool = False,
    ) -> list[JobCreate]:
        """
        Fetch multiple pages of jobs from Arbeitnow.

        Iterates through pages until max_pages is reached or
        no more jobs are returned.

        Args:
            max_pages: Maximum number of pages to fetch (default 5)
            remote_only: If True, only fetch remote jobs

        Returns:
            Combined list of JobCreate objects from all pages

        Example:
            scraper = ArbeitnowScraper()
            all_jobs = await scraper.fetch_all_jobs(max_pages=10)
            print(f"Fetched {len(all_jobs)} jobs total")
        """
        all_jobs: list[JobCreate] = []

        for page in range(1, max_pages + 1):
            jobs = await self.fetch_jobs(page=page, remote_only=remote_only)

            if not jobs:
                # No more jobs, stop pagination
                break

            all_jobs.extend(jobs)

            # Log progress for debugging
            print(f"Arbeitnow: Fetched page {page}, got {len(jobs)} jobs")

        return all_jobs

    def _transform_job(self, raw: dict[str, Any]) -> JobCreate | None:
        """
        Transform Arbeitnow job data to our JobCreate schema.

        This method maps Arbeitnow's field names to our schema:
        - company_name -> company
        - created_at (unix timestamp) -> posted_at (datetime)
        - job_types array -> job_type (first value or "full-time")
        - remote boolean -> appended to location if True

        Args:
            raw: Raw job data from Arbeitnow API

        Returns:
            JobCreate object, or None if required fields are missing

        Field Mapping:
            Arbeitnow          ->  Our Schema
            ─────────────────────────────────
            slug               ->  (used in url)
            company_name       ->  company
            title              ->  title
            description        ->  description
            remote             ->  (appended to location)
            url                ->  url
            tags               ->  (ignored for now)
            job_types          ->  job_type
            location           ->  location
            created_at         ->  posted_at
        """
        try:
            # Required fields - skip job if missing
            title = raw.get("title")
            company = raw.get("company_name")
            url = raw.get("url")

            if not all([title, company, url]):
                return None

            # Location handling
            # Arbeitnow has separate 'location' and 'remote' fields
            location = raw.get("location", "")
            is_remote = raw.get("remote", False)

            # If remote flag is True, append to location
            if is_remote:
                if location:
                    location = f"{location} (Remote)"
                else:
                    location = "Remote"

            # Default to "Unknown" if no location
            if not location:
                location = "Unknown"

            # Job type from array (take first, default to full-time)
            job_types = raw.get("job_types", [])
            job_type = self._normalize_job_type(job_types[0] if job_types else "full-time")

            # Convert Unix timestamp to datetime
            created_at = raw.get("created_at")
            posted_at = None
            if created_at:
                try:
                    posted_at = datetime.fromtimestamp(created_at)
                except (ValueError, TypeError, OSError):
                    # Invalid timestamp, leave as None
                    pass

            # Description - strip HTML for now (could parse later)
            description = raw.get("description", "")

            return JobCreate(
                title=title,
                company=company,
                location=location,
                job_type=job_type,
                description=description,
                url=url,
                source=self.SOURCE_NAME,
                posted_at=posted_at,
                # Salary not provided by Arbeitnow API
                salary_min=None,
                salary_max=None,
                salary_currency=None,
            )

        except Exception as e:
            # Log error but don't crash - skip this job
            print(f"Error transforming Arbeitnow job: {e}")
            return None

    def _normalize_job_type(self, raw_type: str) -> str:
        """
        Normalize Arbeitnow job type to our standard values.

        Arbeitnow uses German and English job types:
        - "berufserfahren" -> "full-time" (experienced professional)
        - "entry" -> "full-time" (entry-level is still full-time)
        - "Working student" -> "part-time"
        - "hilfstätigkeit / student" -> "part-time"
        - "professional / experienced" -> "full-time"

        Args:
            raw_type: Job type string from Arbeitnow

        Returns:
            Normalized job type: full-time, part-time, contract, internship
        """
        raw_lower = raw_type.lower()

        # Part-time indicators
        if any(term in raw_lower for term in ["student", "part-time", "teilzeit"]):
            return "part-time"

        # Internship indicators
        if any(term in raw_lower for term in ["intern", "praktik"]):
            return "internship"

        # Contract indicators
        if any(term in raw_lower for term in ["contract", "freelance", "befristet"]):
            return "contract"

        # Default to full-time
        return "full-time"
