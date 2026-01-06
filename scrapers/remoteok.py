"""
RemoteOK Job Scraper
====================
Fetches remote job listings from RemoteOK API.

RemoteOK is a popular remote job board with jobs from US and global companies.
Their API is free but requires attribution.

API Details:
    Endpoint: https://remoteok.com/api
    Auth: None required (free public API)
    Attribution: Must link back to RemoteOK

Response Format:
    First element is legal/metadata, rest are jobs:
    [
        {"legal": "...", "last_updated": 1234567890},
        {
            "id": "123",
            "slug": "job-slug",
            "company": "Company Name",
            "position": "Job Title",
            "description": "HTML description",
            "location": "Worldwide",
            "salary_min": 50000,
            "salary_max": 100000,
            "tags": ["python", "remote"],
            "date": "2024-01-01T00:00:00+00:00",
            "apply_url": "https://..."
        }
    ]

Usage:
    from scrapers import RemoteOKScraper

    scraper = RemoteOKScraper()
    jobs = await scraper.fetch_jobs()
"""

import httpx
from datetime import datetime
from typing import Any

from schemas.job import JobCreate


class RemoteOKScraper:
    """
    Scraper for RemoteOK job board API.

    Fetches remote jobs - many from US companies.
    All jobs are remote by definition.
    """

    BASE_URL = "https://remoteok.com/api"
    SOURCE_NAME = "remoteok"
    TIMEOUT = 30

    def __init__(self):
        """Initialize the RemoteOK scraper."""
        pass

    async def fetch_jobs(self, limit: int = 100) -> list[JobCreate]:
        """
        Fetch jobs from RemoteOK API.

        The API returns all jobs in a single response (no pagination).
        We limit the results to avoid overwhelming the database.

        Args:
            limit: Maximum number of jobs to return (default 100)

        Returns:
            List of JobCreate objects
        """
        async with httpx.AsyncClient(timeout=self.TIMEOUT) as client:
            # RemoteOK requires a User-Agent header
            headers = {
                "User-Agent": "JobAgent/1.0 (https://jobs.notoriouscsvdemo.com)"
            }
            response = await client.get(self.BASE_URL, headers=headers)
            response.raise_for_status()
            data = response.json()

        # First element is legal/metadata, skip it
        job_data = data[1:] if len(data) > 1 else []

        # Transform jobs
        jobs: list[JobCreate] = []
        for raw_job in job_data[:limit]:
            job = self._transform_job(raw_job)
            if job:
                jobs.append(job)

        print(f"RemoteOK: Fetched {len(jobs)} jobs")
        return jobs

    def _transform_job(self, raw: dict[str, Any]) -> JobCreate | None:
        """
        Transform RemoteOK job data to JobCreate schema.

        Args:
            raw: Raw job data from API

        Returns:
            JobCreate object or None if transformation fails
        """
        try:
            # Required fields
            title = raw.get("position")
            company = raw.get("company")

            if not title or not company:
                return None

            # URL - use apply_url or construct from slug
            url = raw.get("apply_url") or raw.get("url")
            if not url:
                slug = raw.get("slug", "")
                url = f"https://remoteok.com/remote-jobs/{slug}" if slug else None

            if not url:
                return None

            # Location - all RemoteOK jobs are remote
            location = raw.get("location", "Remote")
            if not location or location.lower() == "worldwide":
                location = "Remote (Worldwide)"
            else:
                location = f"{location} (Remote)"

            # Salary (RemoteOK often has salary data)
            salary_min = raw.get("salary_min")
            salary_max = raw.get("salary_max")

            # Parse date
            date_str = raw.get("date")
            posted_at = None
            if date_str:
                try:
                    posted_at = datetime.fromisoformat(date_str.replace("Z", "+00:00"))
                except (ValueError, TypeError):
                    pass

            # Description
            description = raw.get("description", "")

            # Tags for context
            tags = raw.get("tags", [])
            if tags and description:
                description = f"{description}\n\nTags: {', '.join(tags)}"

            return JobCreate(
                title=title,
                company=company,
                location=location,
                job_type="full-time",  # Most RemoteOK jobs are full-time
                description=description,
                url=url,
                source=self.SOURCE_NAME,
                posted_at=posted_at,
                salary_min=salary_min,
                salary_max=salary_max,
                salary_currency="USD" if salary_min or salary_max else None,
            )

        except Exception as e:
            print(f"Error transforming RemoteOK job: {e}")
            return None
