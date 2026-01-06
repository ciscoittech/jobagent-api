"""
Job Model
=========
SQLAlchemy ORM model for job postings.

This model represents a job posting from any source (JobApis, Arbeitnow, etc.).
Each row is a unique job posting with normalized fields across all sources.

Table: jobs
-----------
Stores job postings with fields like title, company, location, salary, etc.

Key design decisions:
1. UUID primary key: Allows generating IDs without database round-trip
2. Source tracking: Know where each job came from for debugging
3. Salary as min/max: Different sources report salary differently
4. Timestamps: Track when jobs were posted vs when we stored them

Indexes:
- Primary key on id (automatic)
- Index on company (for company reliability queries)
- Index on source (for source-specific queries)
- Index on posted_at (for "recent jobs" queries)
- Index on location (for location filtering)

Usage:
    from models.job import Job

    # Create a new job
    job = Job(
        id=str(uuid4()),
        title="Senior Python Developer",
        company="Acme Corp",
        location="Remote",
        ...
    )

    # Query jobs
    result = await db.execute(select(Job).where(Job.location == "Remote"))
    jobs = result.scalars().all()
"""

import uuid
from datetime import datetime
from sqlalchemy import String, Text, Integer, DateTime, Index
from sqlalchemy.orm import Mapped, mapped_column

from db.base import Base


class Job(Base):
    """
    Job posting from any aggregated source.

    Attributes:
        id: UUID primary key (generated client-side)
        title: Job title (e.g., "Senior Python Developer")
        company: Company name (e.g., "Acme Corp")
        location: Job location (e.g., "Remote", "New York, NY", "Berlin, Germany")
        salary_min: Minimum salary in specified currency (nullable if not provided)
        salary_max: Maximum salary in specified currency (nullable if not provided)
        salary_currency: Currency code (e.g., "USD", "EUR", "GBP")
        job_type: Employment type (e.g., "full-time", "part-time", "contract")
        description: Full job description text
        url: Original job posting URL
        source: Where we found this job (e.g., "arbeitnow", "jobapis")
        posted_at: When the job was originally posted (from source)
        created_at: When we stored this job in our database
        updated_at: Last time we updated this record
    """

    __tablename__ = "jobs"

    # Primary key - UUID string for portability
    # Using string instead of UUID type for SQLite compatibility
    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
        doc="UUID primary key"
    )

    # Core job information
    title: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        doc="Job title"
    )

    company: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        index=True,  # Index for company reliability queries
        doc="Company name"
    )

    location: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        index=True,  # Index for location filtering
        doc="Job location (can be 'Remote')"
    )

    # Salary information (all optional - not all jobs include salary)
    salary_min: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        doc="Minimum salary in salary_currency"
    )

    salary_max: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        doc="Maximum salary in salary_currency"
    )

    salary_currency: Mapped[str | None] = mapped_column(
        String(3),
        nullable=True,
        default="USD",
        doc="Currency code (USD, EUR, GBP, etc.)"
    )

    # Job details
    job_type: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
        default="full-time",
        doc="Employment type: full-time, part-time, contract, internship"
    )

    description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        doc="Full job description text"
    )

    url: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
        doc="Original job posting URL"
    )

    # Source tracking
    source: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        index=True,  # Index for source-specific queries
        doc="Source of job posting: arbeitnow, jobapis, etc."
    )

    # Timestamps
    posted_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True,
        index=True,  # Index for "recent jobs" queries
        doc="When job was originally posted (from source)"
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=datetime.utcnow,
        doc="When we stored this job"
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
        doc="Last update timestamp"
    )

    # Composite index for common query pattern: recent jobs by location
    __table_args__ = (
        Index("ix_jobs_location_posted", "location", "posted_at"),
    )

    def __repr__(self) -> str:
        """String representation for debugging."""
        return f"<Job(id={self.id[:8]}..., title='{self.title}', company='{self.company}')>"
