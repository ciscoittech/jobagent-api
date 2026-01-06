"""
Scrapers Package
================
Job scraper implementations for various job board APIs.

This package contains scrapers that fetch jobs from external sources:
- ArbeitnowScraper: Fetches jobs from Arbeitnow (European/remote jobs)

Architecture:
    Scraper -> fetches raw data -> transforms to JobCreate -> JobService saves

Each scraper follows the same pattern:
1. Fetch data from external API
2. Transform to our JobCreate schema
3. Return list of JobCreate objects for saving

Usage:
    from scrapers import ArbeitnowScraper

    scraper = ArbeitnowScraper()
    jobs = await scraper.fetch_jobs(page=1)
    # jobs is a list of JobCreate objects

Adding a new scraper:
1. Create new file in scrapers/ (e.g., jobapis.py)
2. Implement class with fetch_jobs() method
3. Transform external data to JobCreate schema
4. Export from this __init__.py
"""

from scrapers.arbeitnow import ArbeitnowScraper
from scrapers.remoteok import RemoteOKScraper

__all__ = ["ArbeitnowScraper", "RemoteOKScraper"]
