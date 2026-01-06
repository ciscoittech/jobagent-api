"""
Company Schemas
===============
Pydantic models for Company API request/response validation.

This module defines the API contract for company-related endpoints:
- CompanyResponse: What clients receive for company data

Usage:
    # In routers
    @router.get("/companies/{id}", response_model=CompanyResponse)
    async def get_company(id: str, db: AsyncSession = Depends(get_db)):
        ...
"""

from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict


class CompanyResponse(BaseModel):
    """
    Schema for company API responses.

    Used for GET /api/v1/companies/{id} endpoint.
    Includes company information and aggregated statistics.

    Example response:
    {
        "id": "550e8400-e29b-41d4-a716-446655440000",
        "name": "Acme Corp",
        "domain": "acme.com",
        "job_count": 15,
        "first_seen": "2024-01-01T00:00:00Z",
        "last_seen": "2024-01-15T00:00:00Z",
        "created_at": "2024-01-01T00:00:00Z",
        "updated_at": "2024-01-15T00:00:00Z"
    }
    """

    id: str = Field(
        ...,
        description="Company UUID",
        json_schema_extra={"example": "550e8400-e29b-41d4-a716-446655440000"}
    )

    name: str = Field(
        ...,
        description="Company name",
        json_schema_extra={"example": "Acme Corp"}
    )

    domain: str | None = Field(
        default=None,
        description="Company website domain",
        json_schema_extra={"example": "acme.com"}
    )

    job_count: int = Field(
        ...,
        ge=0,
        description="Total jobs posted by this company",
        json_schema_extra={"example": 15}
    )

    first_seen: datetime | None = Field(
        default=None,
        description="When we first saw a job from this company",
        json_schema_extra={"example": "2024-01-01T00:00:00Z"}
    )

    last_seen: datetime | None = Field(
        default=None,
        description="When we last saw a job from this company",
        json_schema_extra={"example": "2024-01-15T00:00:00Z"}
    )

    created_at: datetime = Field(
        ...,
        description="When we created this record",
        json_schema_extra={"example": "2024-01-01T00:00:00Z"}
    )

    updated_at: datetime = Field(
        ...,
        description="Last update timestamp",
        json_schema_extra={"example": "2024-01-15T00:00:00Z"}
    )

    # Enable ORM mode: allows creating from SQLAlchemy model instances
    model_config = ConfigDict(from_attributes=True)
