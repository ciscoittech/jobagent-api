"""
Jobs Router
===========
REST API endpoints for job operations.

This router handles all /api/v1/jobs/* endpoints:
- GET /api/v1/jobs - List jobs with filtering and pagination
- GET /api/v1/jobs/search - Search jobs by keyword
- GET /api/v1/jobs/{id} - Get single job by ID
- POST /api/v1/jobs - Create new job (used by scrapers)
- DELETE /api/v1/jobs/{id} - Delete a job

Architecture:
    HTTP Request -> Router (this file) -> JobService -> Database

The router is responsible for:
1. Parsing HTTP request parameters
2. Calling appropriate service methods
3. Formatting responses
4. Handling errors (404, etc.)

Usage:
    # In main.py
    from routers import jobs
    app.include_router(jobs.router, prefix="/api/v1", tags=["jobs"])

Dependencies:
- JobService for business logic
- get_db for database session injection
- Pydantic schemas for request/response validation
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from db.connection import get_db
from services.job_service import JobService
from schemas.job import (
    JobCreate,
    JobResponse,
    JobListResponse,
    JobSearchParams,
)


# Create router instance
# Tags group endpoints in OpenAPI docs
router = APIRouter()


@router.get("/jobs", response_model=JobListResponse)
async def list_jobs(
    # Query parameters with validation
    q: str | None = Query(
        default=None,
        description="Search query (searches title and description)"
    ),
    location: str | None = Query(
        default=None,
        description="Filter by location"
    ),
    company: str | None = Query(
        default=None,
        description="Filter by company name"
    ),
    job_type: str | None = Query(
        default=None,
        description="Filter by job type (full-time, part-time, contract)"
    ),
    source: str | None = Query(
        default=None,
        description="Filter by source (arbeitnow, jobapis)"
    ),
    limit: int = Query(
        default=20,
        ge=1,
        le=100,
        description="Results per page (max 100)"
    ),
    offset: int = Query(
        default=0,
        ge=0,
        description="Results to skip"
    ),
    db: AsyncSession = Depends(get_db),
):
    """
    List jobs with optional filtering and pagination.

    This endpoint returns a paginated list of jobs. All filters are optional.
    Jobs are ordered by posting date (newest first).

    Query Parameters:
    - q: Search text (matches title and description)
    - location: Filter by location (partial match)
    - company: Filter by company (partial match)
    - job_type: Filter by employment type (exact match)
    - source: Filter by data source (exact match)
    - limit: Results per page (default 20, max 100)
    - offset: Results to skip for pagination

    Example requests:
    - GET /api/v1/jobs (all jobs, default pagination)
    - GET /api/v1/jobs?location=Remote (remote jobs only)
    - GET /api/v1/jobs?q=python&location=Remote (search + filter)
    - GET /api/v1/jobs?limit=10&offset=10 (page 2, 10 per page)

    Returns:
    - jobs: List of job objects
    - total: Total matching jobs (for pagination UI)
    - limit: Current page size
    - offset: Current offset
    """
    # Build params object from query parameters
    params = JobSearchParams(
        q=q,
        location=location,
        company=company,
        job_type=job_type,
        source=source,
        limit=limit,
        offset=offset,
    )

    # Call service layer
    service = JobService(db)
    jobs, total = await service.get_jobs(params)

    return JobListResponse(
        jobs=[JobResponse.model_validate(job) for job in jobs],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/jobs/search", response_model=JobListResponse)
async def search_jobs(
    q: str = Query(
        ...,  # Required parameter
        min_length=1,
        description="Search query"
    ),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    """
    Search jobs by keyword.

    Dedicated search endpoint for simple text search.
    Searches in job title and description.

    Query Parameters:
    - q: Search query (required)
    - limit: Results per page (default 20)
    - offset: Results to skip

    Example:
    - GET /api/v1/jobs/search?q=python%20developer

    Note: For combined search + filters, use GET /api/v1/jobs with q parameter.
    """
    service = JobService(db)
    jobs, total = await service.search_jobs(q, limit=limit, offset=offset)

    return JobListResponse(
        jobs=[JobResponse.model_validate(job) for job in jobs],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/jobs/{job_id}", response_model=JobResponse)
async def get_job(
    job_id: str,
    db: AsyncSession = Depends(get_db),
):
    """
    Get a single job by ID.

    Path Parameters:
    - job_id: UUID of the job

    Returns:
    - Job object if found

    Raises:
    - 404 Not Found if job doesn't exist

    Example:
    - GET /api/v1/jobs/550e8400-e29b-41d4-a716-446655440000
    """
    service = JobService(db)
    job = await service.get_job_by_id(job_id)

    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job with id '{job_id}' not found"
        )

    return JobResponse.model_validate(job)


@router.post("/jobs", response_model=JobResponse, status_code=status.HTTP_201_CREATED)
async def create_job(
    job_data: JobCreate,
    db: AsyncSession = Depends(get_db),
):
    """
    Create a new job.

    Used by job scrapers to add jobs to the database.
    All fields in JobCreate schema are validated automatically.

    Request Body:
    - title: Job title (required)
    - company: Company name (required)
    - location: Job location (required)
    - url: Original posting URL (required)
    - source: Data source name (required)
    - salary_min/max/currency: Salary info (optional)
    - job_type: Employment type (optional, default: full-time)
    - description: Full description (optional)
    - posted_at: Original posting date (optional)

    Returns:
    - Created job with generated ID and timestamps

    Example request body:
    {
        "title": "Senior Python Developer",
        "company": "Acme Corp",
        "location": "Remote",
        "url": "https://example.com/jobs/123",
        "source": "arbeitnow",
        "salary_min": 80000,
        "salary_max": 120000,
        "salary_currency": "USD"
    }
    """
    service = JobService(db)
    job = await service.create_job(job_data)

    return JobResponse.model_validate(job)


@router.delete("/jobs/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_job(
    job_id: str,
    db: AsyncSession = Depends(get_db),
):
    """
    Delete a job by ID.

    Path Parameters:
    - job_id: UUID of the job to delete

    Returns:
    - 204 No Content on success

    Raises:
    - 404 Not Found if job doesn't exist

    Example:
    - DELETE /api/v1/jobs/550e8400-e29b-41d4-a716-446655440000
    """
    service = JobService(db)
    deleted = await service.delete_job(job_id)

    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job with id '{job_id}' not found"
        )

    return None
