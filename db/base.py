"""
SQLAlchemy Base Module
======================
Provides the declarative base class for all ORM models.

What is a declarative base?
- SQLAlchemy uses a "declarative" style for defining models
- All models inherit from a common Base class
- The Base class tracks all models and their table definitions
- When create_all() is called, it creates tables for all registered models

How to use:
    from db.base import Base

    class Job(Base):
        __tablename__ = "jobs"
        id = Column(String, primary_key=True)
        title = Column(String, nullable=False)
        ...

Why a separate file?
- Avoids circular imports (connection.py imports models, models import Base)
- Single source of truth for the Base class
- Easy to add shared functionality to all models later

Dependencies:
- SQLAlchemy 2.0+: Uses new DeclarativeBase style (not old declarative_base())
"""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """
    Base class for all SQLAlchemy ORM models.

    All database models in the application inherit from this class.
    SQLAlchemy uses this to:
    - Track all model definitions
    - Generate CREATE TABLE statements
    - Handle relationships between models

    Example model:
        class Job(Base):
            __tablename__ = "jobs"
            id: Mapped[str] = mapped_column(String, primary_key=True)
            title: Mapped[str] = mapped_column(String(255), nullable=False)
    """
    pass
