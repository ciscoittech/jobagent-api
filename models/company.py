"""
Company Model
=============
SQLAlchemy ORM model for company tracking and reliability scoring.

This model tracks companies that post jobs to help identify:
- Reliable employers (consistent, quality job postings)
- Spam/fake employers (excessive re-posting, quick removal)
- Company patterns (posting frequency, job types)

Table: companies
----------------
Stores company metadata and aggregated statistics.

Key design decisions:
1. Unique company names: Deduplicate companies across job sources
2. Aggregated stats: Track posting patterns without complex queries
3. Future reliability scoring: Fields support pattern detection

Reliability Scoring (Future Implementation):
- High posting frequency + quick removal = potential spam
- Consistent postings over time = reliable employer
- Same job re-posted multiple times = suspicious

Usage:
    from models.company import Company

    # Create or update company
    company = Company(
        id=str(uuid4()),
        name="Acme Corp",
        domain="acme.com",
        job_count=1,
        first_seen=datetime.utcnow(),
        last_seen=datetime.utcnow(),
    )

    # Query companies
    result = await db.execute(
        select(Company).where(Company.job_count > 10)
    )
    active_companies = result.scalars().all()
"""

import uuid
from datetime import datetime
from sqlalchemy import String, Integer, DateTime
from sqlalchemy.orm import Mapped, mapped_column

from db.base import Base


class Company(Base):
    """
    Company information for job posting reliability tracking.

    This model aggregates data about companies that post jobs,
    enabling future reliability scoring to filter out spam.

    Attributes:
        id: UUID primary key
        name: Company name (unique across all sources)
        domain: Company website domain (e.g., "acme.com")
        job_count: Total number of jobs we've seen from this company
        first_seen: Date of first job posting from this company
        last_seen: Date of most recent job posting
        created_at: When we created this company record
        updated_at: Last time we updated this record
    """

    __tablename__ = "companies"

    # Primary key
    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
        doc="UUID primary key"
    )

    # Company identification
    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        unique=True,  # One record per company name
        index=True,
        doc="Company name (unique)"
    )

    domain: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
        doc="Company website domain"
    )

    # Aggregated statistics
    # These are updated each time we see a job from this company
    job_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        doc="Total jobs posted by this company"
    )

    first_seen: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True,
        doc="When we first saw a job from this company"
    )

    last_seen: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True,
        doc="When we last saw a job from this company"
    )

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=datetime.utcnow,
        doc="When we created this record"
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
        doc="Last update timestamp"
    )

    def __repr__(self) -> str:
        """String representation for debugging."""
        return f"<Company(id={self.id[:8]}..., name='{self.name}', jobs={self.job_count})>"
