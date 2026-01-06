"""
Schemas Package
===============
Pydantic models for API request/response validation.

This package contains all API data transfer objects (DTOs):
- JobCreate, JobResponse, etc.: Job-related API schemas
- CompanyResponse: Company-related API schemas

Schemas vs Models:
- Schemas (this package): Pydantic classes for API validation and serialization
- Models (models/): SQLAlchemy ORM classes that map to database tables

Why separate schemas from models?
1. Decoupling: API contract can differ from database schema
2. Validation: Pydantic provides automatic request validation
3. Documentation: Schemas auto-generate OpenAPI docs
4. Security: Control what fields are exposed in API responses

Import pattern:
    from schemas.job import JobCreate, JobResponse
    from schemas.company import CompanyResponse

    # Or import all at once
    from schemas import JobCreate, JobResponse, CompanyResponse
"""

from schemas.job import (
    JobCreate,
    JobResponse,
    JobListResponse,
    JobSearchParams,
)
from schemas.company import CompanyResponse

__all__ = [
    "JobCreate",
    "JobResponse",
    "JobListResponse",
    "JobSearchParams",
    "CompanyResponse",
]
