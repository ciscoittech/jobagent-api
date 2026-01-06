from langchain_core.tools import tool
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
import uuid

# These will be injected at runtime
_db_session: AsyncSession | None = None
_account_id: str | None = None


def set_context(db: AsyncSession, account_id: str | None):
    """Set the database session and account context for tools"""
    global _db_session, _account_id
    _db_session = db
    _account_id = account_id


@tool
async def add_keyword(
    keyword: str,
    category: str = "industry",
    priority: str = "normal"
) -> dict:
    """Add a new keyword to monitor on Twitter. The system will discover tweets matching this keyword.

    Args:
        keyword: The keyword or phrase to monitor (min 2 chars)
        category: Category for organizing - one of: product, competitor, industry, pain_point
        priority: Priority level - one of: low, normal, high
    """
    if not _account_id:
        return {"success": False, "error": "No Twitter account linked. Please connect your account first."}

    if len(keyword) < 2:
        return {"success": False, "error": "Keyword must be at least 2 characters."}

    # Check if exists
    result = await _db_session.execute(
        text("SELECT id FROM engagement_keywords WHERE account_id = :account_id AND keyword = :keyword"),
        {"account_id": _account_id, "keyword": keyword}
    )
    if result.fetchone():
        return {"success": False, "error": f'Keyword "{keyword}" already exists.'}

    # Insert
    new_id = str(uuid.uuid4())
    await _db_session.execute(
        text("""
            INSERT INTO engagement_keywords (id, account_id, keyword, category, priority, match_type, is_active, created_at, updated_at)
            VALUES (:id, :account_id, :keyword, :category, :priority, 'contains', true, NOW(), NOW())
        """),
        {"id": new_id, "account_id": _account_id, "keyword": keyword, "category": category, "priority": priority}
    )
    await _db_session.commit()

    return {
        "success": True,
        "message": f'Added keyword "{keyword}" ({category}, {priority} priority). It will be included in the next discovery scan.',
        "keyword_id": new_id
    }


@tool
async def remove_keyword(keyword: str) -> dict:
    """Remove a keyword from monitoring.

    Args:
        keyword: The keyword to remove
    """
    if not _account_id:
        return {"success": False, "error": "No Twitter account linked."}

    result = await _db_session.execute(
        text("SELECT id FROM engagement_keywords WHERE account_id = :account_id AND keyword = :keyword"),
        {"account_id": _account_id, "keyword": keyword}
    )
    row = result.fetchone()
    if not row:
        return {"success": False, "error": f'Keyword "{keyword}" not found.'}

    await _db_session.execute(
        text("DELETE FROM engagement_keywords WHERE id = :id"),
        {"id": row[0]}
    )
    await _db_session.commit()

    return {"success": True, "message": f'Removed keyword "{keyword}".'}


@tool
async def toggle_keyword(keyword: str, active: bool) -> dict:
    """Enable or disable a keyword without removing it.

    Args:
        keyword: The keyword to toggle
        active: Whether to enable (true) or disable (false) the keyword
    """
    if not _account_id:
        return {"success": False, "error": "No Twitter account linked."}

    result = await _db_session.execute(
        text("SELECT id FROM engagement_keywords WHERE account_id = :account_id AND keyword = :keyword"),
        {"account_id": _account_id, "keyword": keyword}
    )
    row = result.fetchone()
    if not row:
        return {"success": False, "error": f'Keyword "{keyword}" not found.'}

    await _db_session.execute(
        text("UPDATE engagement_keywords SET is_active = :active, updated_at = NOW() WHERE id = :id"),
        {"id": row[0], "active": active}
    )
    await _db_session.commit()

    status = "enabled" if active else "disabled"
    return {"success": True, "message": f'Keyword "{keyword}" is now {status}.'}


@tool
async def get_keywords() -> dict:
    """Get all keywords the user is monitoring."""
    if not _account_id:
        return {"success": False, "error": "No Twitter account linked.", "keywords": []}

    result = await _db_session.execute(
        text("""
            SELECT keyword, category, priority, is_active
            FROM engagement_keywords
            WHERE account_id = :account_id
            ORDER BY created_at DESC
        """),
        {"account_id": _account_id}
    )
    rows = result.fetchall()

    keywords = [
        {"keyword": r[0], "category": r[1], "priority": r[2], "is_active": r[3]}
        for r in rows
    ]
    active = [k for k in keywords if k["is_active"]]
    inactive = [k for k in keywords if not k["is_active"]]

    return {
        "success": True,
        "total": len(keywords),
        "active": len(active),
        "inactive": len(inactive),
        "keywords": keywords
    }
