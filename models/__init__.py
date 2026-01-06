"""
Models Package
==============
SQLAlchemy ORM models for the Jobs API.

This package contains all database table definitions:
- Job: Job postings from various sources
- Company: Company information for reliability tracking

Models vs Schemas:
- Models (this package): SQLAlchemy ORM classes that map to database tables
- Schemas (schemas/): Pydantic classes for API request/response validation

Import pattern:
    from models.job import Job
    from models.company import Company

    # Or import all at once
    from models import Job, Company
"""

from models.job import Job
from models.company import Company

__all__ = ["Job", "Company"]
