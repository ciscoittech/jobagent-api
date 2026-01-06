"""
Job Service Layer
=================
Business logic for job operations.

This module sits between the API routers and the database models.
It handles all job-related business logic:
- Creating new jobs
- Querying jobs with filters
- Searching jobs by keyword
- Pagination

Why a separate service layer?
1. Keeps routers thin (HTTP concerns only)
2. Business logic is testable independently
3. Can be reused by Telegram bot later
4. Single place for query optimization

Architecture:
    Router (HTTP) -> Service (Business Logic) -> Model (Database)

Usage:
    from services.job_service import JobService

    # In a router
    @router.get("/jobs")
    async def list_jobs(db: AsyncSession = Depends(get_db)):
        service = JobService(db)
        jobs, total = await service.get_jobs(location="Remote", limit=20)
        return {"jobs": jobs, "total": total}

Dependencies:
- SQLAlchemy AsyncSession for database operations
- Job model for ORM operations
- JobCreate schema for data validation
"""

from datetime import datetime
from sqlalchemy import select, func, or_
from sqlalchemy.ext.asyncio import AsyncSession

from models.job import Job
from schemas.job import JobCreate, JobSearchParams


class JobService:
    """
    Service class for job-related operations.

    This class encapsulates all database operations for jobs,
    providing a clean interface for routers to use.

    Attributes:
        db: SQLAlchemy async session for database operations
    """

    def __init__(self, db: AsyncSession):
        """
        Initialize job service with database session.

        Args:
            db: SQLAlchemy AsyncSession from dependency injection
        """
        self.db = db

    async def create_job(self, job_data: JobCreate) -> Job:
        """
        Create a new job in the database.

        This method:
        1. Converts Pydantic schema to SQLAlchemy model
        2. Adds to session and commits
        3. Refreshes to get generated fields (id, timestamps)

        Args:
            job_data: Validated job data from API request

        Returns:
            Created Job model instance with id and timestamps

        Example:
            job = await service.create_job(JobCreate(
                title="Python Developer",
                company="Acme",
                location="Remote",
                url="https://example.com/job/1",
                source="arbeitnow"
            ))
            print(job.id)  # UUID assigned by database
        """
        # Convert Pydantic model to dict, then create SQLAlchemy model
        job = Job(**job_data.model_dump())

        # Add to session, commit, and refresh to get generated fields
        self.db.add(job)
        await self.db.commit()
        await self.db.refresh(job)

        return job

    async def get_job_by_id(self, job_id: str) -> Job | None:
        """
        Get a single job by its ID.

        Args:
            job_id: UUID string of the job

        Returns:
            Job model if found, None otherwise

        Example:
            job = await service.get_job_by_id("550e8400-e29b-41d4-a716-446655440000")
            if job:
                print(job.title)
        """
        result = await self.db.execute(
            select(Job).where(Job.id == job_id)
        )
        return result.scalar_one_or_none()

    async def get_jobs(
        self,
        params: JobSearchParams | None = None,
    ) -> tuple[list[Job], int]:
        """
        Get jobs with optional filtering and pagination.

        This method builds a dynamic query based on provided filters.
        All filters are optional - omitted filters mean "no filter".

        Args:
            params: Search parameters (filters + pagination)

        Returns:
            Tuple of (list of jobs, total count)

        Query building:
        1. Start with base query
        2. Add WHERE clauses for each non-None filter
        3. Add ORDER BY (most recent first)
        4. Add LIMIT/OFFSET for pagination
        5. Execute separate COUNT query for total

        Example:
            # Get all remote Python jobs
            params = JobSearchParams(location="Remote", q="python")
            jobs, total = await service.get_jobs(params)
            print(f"Found {total} jobs, showing {len(jobs)}")
        """
        # Use default params if none provided
        if params is None:
            params = JobSearchParams()

        # Build base query
        query = select(Job)

        # Apply filters (only if value is provided)
        if params.location:
            # Case-insensitive location match
            query = query.where(Job.location.ilike(f"%{params.location}%"))

        if params.company:
            query = query.where(Job.company.ilike(f"%{params.company}%"))

        if params.job_type:
            query = query.where(Job.job_type == params.job_type)

        if params.source:
            query = query.where(Job.source == params.source)

        # Text search in title and description
        if params.q:
            search_term = f"%{params.q}%"
            query = query.where(
                or_(
                    Job.title.ilike(search_term),
                    Job.description.ilike(search_term)
                )
            )

        # Get total count (before pagination)
        # We need a separate count query because LIMIT affects row count
        count_query = select(func.count()).select_from(query.subquery())
        total_result = await self.db.execute(count_query)
        total = total_result.scalar_one()

        # Apply ordering and pagination
        # Order by posted_at descending (newest first), fallback to created_at
        query = query.order_by(Job.posted_at.desc().nulls_last(), Job.created_at.desc())
        query = query.limit(params.limit).offset(params.offset)

        # Execute query
        result = await self.db.execute(query)
        jobs = list(result.scalars().all())

        return jobs, total

    async def search_jobs(self, query: str, limit: int = 20, offset: int = 0) -> tuple[list[Job], int]:
        """
        Search jobs by keyword in title and description.

        Convenience method that wraps get_jobs with search parameter.
        Use this for simple text search without other filters.

        Args:
            query: Search string to match against title/description
            limit: Max results to return (default 20)
            offset: Results to skip for pagination (default 0)

        Returns:
            Tuple of (list of matching jobs, total count)

        Example:
            jobs, total = await service.search_jobs("remote python")
            for job in jobs:
                print(f"{job.title} at {job.company}")
        """
        params = JobSearchParams(q=query, limit=limit, offset=offset)
        return await self.get_jobs(params)

    async def delete_job(self, job_id: str) -> bool:
        """
        Delete a job by its ID.

        Args:
            job_id: UUID string of the job to delete

        Returns:
            True if job was deleted, False if not found

        Example:
            deleted = await service.delete_job("550e8400-...")
            if deleted:
                print("Job deleted")
            else:
                print("Job not found")
        """
        job = await self.get_job_by_id(job_id)
        if job:
            await self.db.delete(job)
            await self.db.commit()
            return True
        return False
