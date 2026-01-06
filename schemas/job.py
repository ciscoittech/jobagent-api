"""
Job Schemas
===========
Pydantic models for Job API request/response validation.

This module defines the API contract for job-related endpoints:
- JobCreate: What clients send when creating a job
- JobResponse: What clients receive for a single job
- JobListResponse: What clients receive for job lists (with pagination)
- JobSearchParams: Query parameters for filtering/searching jobs

Schema Hierarchy:
    JobBase (shared fields)
        ├── JobCreate (for POST /api/v1/jobs)
        └── JobResponse (for GET responses)

Usage:
    # In routers
    @router.post("/jobs", response_model=JobResponse)
    async def create_job(job: JobCreate, db: AsyncSession = Depends(get_db)):
        ...

    @router.get("/jobs", response_model=JobListResponse)
    async def list_jobs(params: JobSearchParams = Depends()):
        ...

Validation:
- Pydantic automatically validates incoming data
- Invalid requests return 422 Unprocessable Entity with details
- OpenAPI docs are auto-generated from these schemas
"""

from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict


class JobBase(BaseModel):
    """
    Base schema with shared job fields.

    Used as parent class for JobCreate and JobResponse.
    Contains all the core job information fields.
    """

    title: str = Field(
        ...,
        min_length=1,
        max_length=255,
        description="Job title",
        json_schema_extra={"example": "Senior Python Developer"}
    )

    company: str = Field(
        ...,
        min_length=1,
        max_length=255,
        description="Company name",
        json_schema_extra={"example": "Acme Corp"}
    )

    location: str = Field(
        ...,
        min_length=1,
        max_length=255,
        description="Job location (can be 'Remote')",
        json_schema_extra={"example": "Remote"}
    )

    salary_min: int | None = Field(
        default=None,
        ge=0,
        description="Minimum salary",
        json_schema_extra={"example": 80000}
    )

    salary_max: int | None = Field(
        default=None,
        ge=0,
        description="Maximum salary",
        json_schema_extra={"example": 120000}
    )

    salary_currency: str | None = Field(
        default="USD",
        max_length=3,
        description="Currency code",
        json_schema_extra={"example": "USD"}
    )

    job_type: str | None = Field(
        default="full-time",
        max_length=50,
        description="Employment type",
        json_schema_extra={"example": "full-time"}
    )

    description: str | None = Field(
        default=None,
        description="Full job description",
        json_schema_extra={"example": "We are looking for a Senior Python Developer..."}
    )

    url: str = Field(
        ...,
        max_length=500,
        description="Original job posting URL",
        json_schema_extra={"example": "https://example.com/jobs/123"}
    )

    source: str = Field(
        ...,
        max_length=50,
        description="Source of job posting",
        json_schema_extra={"example": "arbeitnow"}
    )

    posted_at: datetime | None = Field(
        default=None,
        description="When job was originally posted",
        json_schema_extra={"example": "2024-01-15T10:30:00Z"}
    )


class JobCreate(JobBase):
    """
    Schema for creating a new job.

    Used for POST /api/v1/jobs endpoint.
    Inherits all fields from JobBase.

    Example request body:
    {
        "title": "Senior Python Developer",
        "company": "Acme Corp",
        "location": "Remote",
        "salary_min": 80000,
        "salary_max": 120000,
        "salary_currency": "USD",
        "job_type": "full-time",
        "description": "We are looking for...",
        "url": "https://example.com/jobs/123",
        "source": "arbeitnow",
        "posted_at": "2024-01-15T10:30:00Z"
    }
    """
    pass


class JobResponse(JobBase):
    """
    Schema for job API responses.

    Used for GET /api/v1/jobs/{id} and in JobListResponse.
    Includes all JobBase fields plus database-generated fields.

    Additional fields:
    - id: UUID assigned by database
    - created_at: When we stored the job
    - updated_at: Last modification time
    """

    id: str = Field(
        ...,
        description="Job UUID",
        json_schema_extra={"example": "550e8400-e29b-41d4-a716-446655440000"}
    )

    created_at: datetime = Field(
        ...,
        description="When job was stored in our database",
        json_schema_extra={"example": "2024-01-15T12:00:00Z"}
    )

    updated_at: datetime = Field(
        ...,
        description="Last update timestamp",
        json_schema_extra={"example": "2024-01-15T12:00:00Z"}
    )

    # Enable ORM mode: allows creating from SQLAlchemy model instances
    model_config = ConfigDict(from_attributes=True)


class JobListResponse(BaseModel):
    """
    Schema for paginated job list responses.

    Used for GET /api/v1/jobs endpoint.
    Includes list of jobs plus pagination metadata.

    Example response:
    {
        "jobs": [...],
        "total": 100,
        "limit": 20,
        "offset": 0
    }
    """

    jobs: list[JobResponse] = Field(
        ...,
        description="List of jobs"
    )

    total: int = Field(
        ...,
        ge=0,
        description="Total number of matching jobs",
        json_schema_extra={"example": 100}
    )

    limit: int = Field(
        ...,
        ge=1,
        description="Number of jobs per page",
        json_schema_extra={"example": 20}
    )

    offset: int = Field(
        ...,
        ge=0,
        description="Number of jobs skipped",
        json_schema_extra={"example": 0}
    )


class JobSearchParams(BaseModel):
    """
    Query parameters for job search/filter endpoints.

    Used as FastAPI dependency for GET /api/v1/jobs.
    All fields are optional - omitted fields mean "no filter".

    Example usage in router:
        @router.get("/jobs")
        async def list_jobs(params: JobSearchParams = Depends()):
            # params.location will be None if not provided
            ...

    Example request:
        GET /api/v1/jobs?location=Remote&job_type=full-time&limit=10
    """

    # Text search
    q: str | None = Field(
        default=None,
        description="Search query (searches title and description)",
        json_schema_extra={"example": "python developer"}
    )

    # Filters
    location: str | None = Field(
        default=None,
        description="Filter by location",
        json_schema_extra={"example": "Remote"}
    )

    company: str | None = Field(
        default=None,
        description="Filter by company name",
        json_schema_extra={"example": "Acme Corp"}
    )

    job_type: str | None = Field(
        default=None,
        description="Filter by job type",
        json_schema_extra={"example": "full-time"}
    )

    source: str | None = Field(
        default=None,
        description="Filter by source",
        json_schema_extra={"example": "arbeitnow"}
    )

    # Pagination
    limit: int = Field(
        default=20,
        ge=1,
        le=100,
        description="Number of results per page (max 100)",
        json_schema_extra={"example": 20}
    )

    offset: int = Field(
        default=0,
        ge=0,
        description="Number of results to skip",
        json_schema_extra={"example": 0}
    )
