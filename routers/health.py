from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text

from db.connection import get_db
from config import get_settings

router = APIRouter()


@router.get("/health")
async def health_check(db: AsyncSession = Depends(get_db)):
    """Health check endpoint"""
    settings = get_settings()

    # Check DB
    db_status = "ok"
    try:
        await db.execute(text("SELECT 1"))
    except Exception as e:
        db_status = f"error: {str(e)}"

    # Check LLM config
    llm_status = "ok" if settings.openrouter_api_key else "missing API key"

    # Check Langfuse config
    langfuse_status = "ok" if settings.langfuse_secret_key else "not configured"

    return {
        "status": "healthy" if db_status == "ok" else "degraded",
        "services": {
            "database": db_status,
            "llm": llm_status,
            "langfuse": langfuse_status,
        },
        "model": settings.default_model,
    }
