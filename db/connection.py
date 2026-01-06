"""
Database Connection Module
==========================
Handles database connection setup for both SQLite (local dev) and PostgreSQL (production).

This module provides:
- Async database engine creation
- Session factory for dependency injection
- Auto-detection of database type from URL

How it works:
1. On startup, init_db() is called from main.py lifespan
2. It reads DATABASE_URL from config and creates appropriate engine
3. For SQLite: uses aiosqlite driver (async SQLite)
4. For PostgreSQL: uses asyncpg driver with SSL handling
5. Creates async_session_factory for FastAPI dependency injection

Usage in routers:
    from db.connection import get_db

    @router.get("/items")
    async def get_items(db: AsyncSession = Depends(get_db)):
        result = await db.execute(select(Item))
        return result.scalars().all()

Dependencies:
- aiosqlite: Async SQLite driver
- asyncpg: Async PostgreSQL driver (for production)
- SQLAlchemy 2.0+: ORM with async support
"""

import ssl
from urllib.parse import urlparse, parse_qs, urlencode, urlunparse
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker

from config import get_settings

# Global engine and session factory
# These are initialized once on startup and reused for all requests
engine = None
async_session_factory = None


def is_sqlite_url(db_url: str) -> bool:
    """
    Check if the database URL is for SQLite.

    SQLite URLs start with 'sqlite' (e.g., sqlite+aiosqlite:///./jobs.db)
    PostgreSQL URLs start with 'postgres' or 'postgresql'
    """
    return db_url.startswith("sqlite")


def convert_postgres_url_for_asyncpg(db_url: str) -> tuple[str, dict]:
    """
    Convert PostgreSQL URL to asyncpg format, handling sslmode parameter.

    Why this is needed:
    - Neon and other cloud Postgres providers use 'sslmode=require' in URLs
    - asyncpg doesn't understand 'sslmode' - it needs an SSL context object
    - This function converts the URL and creates proper SSL settings

    Args:
        db_url: PostgreSQL connection URL (e.g., postgres://user:pass@host/db?sslmode=require)

    Returns:
        tuple of (converted_url, connect_args_dict)
        - converted_url: URL with postgresql+asyncpg:// scheme, sslmode removed
        - connect_args_dict: SSL context if needed, empty dict otherwise
    """
    # Convert protocol prefix to asyncpg format
    if db_url.startswith("postgres://"):
        db_url = db_url.replace("postgres://", "postgresql+asyncpg://", 1)
    elif db_url.startswith("postgresql://"):
        db_url = db_url.replace("postgresql://", "postgresql+asyncpg://", 1)

    # Parse URL and extract query params
    parsed = urlparse(db_url)
    query_params = parse_qs(parsed.query)

    connect_args = {}

    # Handle sslmode -> ssl conversion for asyncpg
    if "sslmode" in query_params:
        sslmode = query_params.pop("sslmode")[0]
        if sslmode == "require":
            # SSL required but no verification (Neon uses this by default)
            ssl_context = ssl.create_default_context()
            ssl_context.check_hostname = False
            ssl_context.verify_mode = ssl.CERT_NONE
            connect_args["ssl"] = ssl_context
        elif sslmode in ("verify-ca", "verify-full"):
            # Full SSL verification - recommended for production
            ssl_context = ssl.create_default_context()
            ssl_context.check_hostname = (sslmode == "verify-full")
            connect_args["ssl"] = ssl_context

    # Rebuild URL without sslmode parameter
    new_query = urlencode({k: v[0] for k, v in query_params.items()}, doseq=False)
    new_parsed = parsed._replace(query=new_query)
    new_url = urlunparse(new_parsed)

    return new_url, connect_args


async def init_db():
    """
    Initialize database connection on application startup.

    This function:
    1. Reads DATABASE_URL from settings
    2. Detects database type (SQLite or PostgreSQL)
    3. Creates appropriate async engine
    4. Creates session factory for dependency injection
    5. Tests the connection

    Called from main.py lifespan context manager.
    """
    global engine, async_session_factory
    settings = get_settings()

    db_url = settings.database_url

    if is_sqlite_url(db_url):
        # SQLite Configuration
        # -------------------
        # SQLite is single-file, no connection pooling needed
        # check_same_thread=False required for async access
        engine = create_async_engine(
            db_url,
            echo=settings.debug,  # Log SQL statements in debug mode
            connect_args={"check_same_thread": False},
        )
        print(f"Using SQLite database")
    else:
        # PostgreSQL Configuration
        # -----------------------
        # Production database with connection pooling and SSL
        db_url, connect_args = convert_postgres_url_for_asyncpg(db_url)
        engine = create_async_engine(
            db_url,
            echo=settings.debug,
            pool_pre_ping=True,  # Verify connections before use
            connect_args=connect_args,
        )
        print(f"Using PostgreSQL database")

    # Create session factory
    # ---------------------
    # This creates AsyncSession instances for each request
    # expire_on_commit=False: Keep data accessible after commit
    async_session_factory = async_sessionmaker(
        engine,
        class_=AsyncSession,
        expire_on_commit=False
    )

    # Import models to register them with SQLAlchemy
    # This must happen before create_all() so tables are created
    from db.base import Base
    from models import job, company  # noqa: F401 - imports register models

    # Create all tables if they don't exist
    # This is safe to run multiple times - only creates missing tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    print(f"Database initialized successfully")


async def close_db():
    """
    Close database connection on application shutdown.

    Called from main.py lifespan context manager.
    Ensures all connections are properly closed.
    """
    global engine
    if engine:
        await engine.dispose()
        print("Database connection closed")


async def get_db() -> AsyncSession:
    """
    FastAPI dependency for database sessions.

    Usage in routers:
        @router.get("/jobs")
        async def list_jobs(db: AsyncSession = Depends(get_db)):
            # db is an AsyncSession, auto-closed after request
            result = await db.execute(select(Job))
            return result.scalars().all()

    Yields:
        AsyncSession: Database session, automatically closed after request
    """
    async with async_session_factory() as session:
        yield session


def get_session_factory():
    """
    Get the session factory after init_db() has been called.

    Use this for non-FastAPI contexts (e.g., poll_bot.py) where you need
    direct access to the session factory after database initialization.

    Returns:
        async_sessionmaker: The session factory, or None if not initialized
    """
    return async_session_factory
