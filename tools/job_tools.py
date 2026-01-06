"""
Job Tools for LangChain Agent
=============================
LangChain tools for searching and querying jobs from the database.

These tools are used by the JobAgent to:
- Search jobs by keyword
- Filter jobs by location, job type, company
- Get job statistics
- Trigger job scraping

Tool Pattern:
- Each tool is decorated with @tool
- Tools are async functions
- Tools receive a database session via set_context()
- Tools return structured dicts for the LLM

Usage:
    from tools.job_tools import search_jobs, get_job_stats, JOB_TOOLS

    # Set context before using tools
    set_job_context(db_session)

    # Tools are called by the LangChain agent
    result = await search_jobs.ainvoke({"query": "python developer"})
"""

from langchain_core.tools import tool
from sqlalchemy import select, func, or_
from sqlalchemy.ext.asyncio import AsyncSession

from models.job import Job

# Module-level context for database session
# Set via set_job_context() before using tools
_db_session: AsyncSession | None = None


def set_job_context(db: AsyncSession):
    """
    Set the database session for job tools.

    Must be called before any tool is invoked.
    The agent sets this when processing a message.

    Args:
        db: SQLAlchemy AsyncSession
    """
    global _db_session
    _db_session = db


@tool
async def search_jobs(
    query: str,
    location: str | None = None,
    job_type: str | None = None,
    limit: int = 5
) -> dict:
    """Search for jobs matching a query. Use this when user asks about job listings.

    Args:
        query: Search terms to match in job title or description (e.g., "python developer", "data scientist")
        location: Optional location filter (e.g., "Remote", "Berlin", "Germany")
        job_type: Optional job type filter (e.g., "full-time", "part-time", "contract")
        limit: Maximum number of jobs to return (1-10, default 5)
    """
    if not _db_session:
        return {"success": False, "error": "Database not connected", "jobs": []}

    # Clamp limit
    limit = max(1, min(10, limit))

    # Build query
    stmt = select(Job)

    # Text search in title and description
    if query:
        search_term = f"%{query}%"
        stmt = stmt.where(
            or_(
                Job.title.ilike(search_term),
                Job.description.ilike(search_term)
            )
        )

    # Location filter
    if location:
        stmt = stmt.where(Job.location.ilike(f"%{location}%"))

    # Job type filter
    if job_type:
        stmt = stmt.where(Job.job_type == job_type.lower())

    # Order by most recent and limit
    stmt = stmt.order_by(Job.created_at.desc()).limit(limit)

    result = await _db_session.execute(stmt)
    jobs = result.scalars().all()

    # Format for LLM response
    job_list = [
        {
            "title": job.title,
            "company": job.company,
            "location": job.location,
            "job_type": job.job_type,
            "url": job.url,
            "posted": job.posted_at.strftime("%Y-%m-%d") if job.posted_at else "Unknown",
        }
        for job in jobs
    ]

    return {
        "success": True,
        "count": len(job_list),
        "jobs": job_list,
        "summary": f"Found {len(job_list)} jobs matching '{query}'" + (f" in {location}" if location else "")
    }


@tool
async def get_job_stats() -> dict:
    """Get overall job statistics. Use this when user asks about available jobs or wants an overview."""
    if not _db_session:
        return {"success": False, "error": "Database not connected"}

    # Total jobs
    total_result = await _db_session.execute(select(func.count(Job.id)))
    total_jobs = total_result.scalar_one()

    # Jobs by source
    source_result = await _db_session.execute(
        select(Job.source, func.count(Job.id))
        .group_by(Job.source)
    )
    sources = {row[0]: row[1] for row in source_result.fetchall()}

    # Remote jobs count
    remote_result = await _db_session.execute(
        select(func.count(Job.id)).where(Job.location.ilike("%remote%"))
    )
    remote_jobs = remote_result.scalar_one()

    # Jobs by type
    type_result = await _db_session.execute(
        select(Job.job_type, func.count(Job.id))
        .group_by(Job.job_type)
    )
    job_types = {row[0] or "unknown": row[1] for row in type_result.fetchall()}

    # Top companies
    company_result = await _db_session.execute(
        select(Job.company, func.count(Job.id))
        .group_by(Job.company)
        .order_by(func.count(Job.id).desc())
        .limit(5)
    )
    top_companies = [{"name": row[0], "count": row[1]} for row in company_result.fetchall()]

    return {
        "success": True,
        "stats": {
            "total_jobs": total_jobs,
            "remote_jobs": remote_jobs,
            "sources": sources,
            "job_types": job_types,
            "top_companies": top_companies,
        },
        "summary": f"Database contains {total_jobs} jobs total, {remote_jobs} are remote positions."
    }


@tool
async def get_recent_jobs(limit: int = 5) -> dict:
    """Get the most recently added jobs. Use this when user wants to see new or fresh job postings.

    Args:
        limit: Number of recent jobs to return (1-10, default 5)
    """
    if not _db_session:
        return {"success": False, "error": "Database not connected", "jobs": []}

    limit = max(1, min(10, limit))

    result = await _db_session.execute(
        select(Job)
        .order_by(Job.created_at.desc())
        .limit(limit)
    )
    jobs = result.scalars().all()

    job_list = [
        {
            "title": job.title,
            "company": job.company,
            "location": job.location,
            "job_type": job.job_type,
            "url": job.url,
            "posted": job.posted_at.strftime("%Y-%m-%d") if job.posted_at else "Unknown",
        }
        for job in jobs
    ]

    return {
        "success": True,
        "count": len(job_list),
        "jobs": job_list,
        "summary": f"Here are the {len(job_list)} most recently added jobs."
    }


@tool
async def get_remote_jobs(
    query: str | None = None,
    limit: int = 5
) -> dict:
    """Get remote job listings. Use this when user specifically asks for remote or work-from-home positions.

    Args:
        query: Optional search terms to filter remote jobs
        limit: Number of jobs to return (1-10, default 5)
    """
    if not _db_session:
        return {"success": False, "error": "Database not connected", "jobs": []}

    limit = max(1, min(10, limit))

    stmt = select(Job).where(Job.location.ilike("%remote%"))

    if query:
        search_term = f"%{query}%"
        stmt = stmt.where(
            or_(
                Job.title.ilike(search_term),
                Job.description.ilike(search_term)
            )
        )

    stmt = stmt.order_by(Job.created_at.desc()).limit(limit)

    result = await _db_session.execute(stmt)
    jobs = result.scalars().all()

    job_list = [
        {
            "title": job.title,
            "company": job.company,
            "location": job.location,
            "job_type": job.job_type,
            "url": job.url,
            "posted": job.posted_at.strftime("%Y-%m-%d") if job.posted_at else "Unknown",
        }
        for job in jobs
    ]

    return {
        "success": True,
        "count": len(job_list),
        "jobs": job_list,
        "summary": f"Found {len(job_list)} remote jobs" + (f" matching '{query}'" if query else "")
    }


@tool
async def trigger_scrape(source: str = "arbeitnow", pages: int = 2) -> dict:
    """Trigger a job scrape to fetch new jobs. Use this when user asks to refresh or update the job listings.

    Args:
        source: Which job source to scrape (currently only "arbeitnow" is supported)
        pages: Number of pages to fetch (1-5, default 2)
    """
    if not _db_session:
        return {"success": False, "error": "Database not connected"}

    pages = max(1, min(5, pages))

    # Import here to avoid circular imports
    from services.scraper_service import ScraperService

    try:
        service = ScraperService(_db_session)
        result = await service.run_arbeitnow_scraper(max_pages=pages)

        return {
            "success": True,
            "result": {
                "source": result.source,
                "fetched": result.total_fetched,
                "new": result.new_jobs,
                "duplicates": result.duplicates,
            },
            "summary": f"Scraped {result.total_fetched} jobs from {source}, added {result.new_jobs} new jobs."
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


# All job tools for the agent
JOB_TOOLS = [
    search_jobs,
    get_job_stats,
    get_recent_jobs,
    get_remote_jobs,
    trigger_scrape,
]
