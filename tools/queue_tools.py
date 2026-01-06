from langchain_core.tools import tool
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

# These will be injected at runtime via keyword_tools.set_context
from .keyword_tools import _db_session, _account_id


@tool
async def get_queue_items(status: str = "pending", limit: int = 5) -> dict:
    """Get items from the reply queue. Shows drafted replies waiting for review.

    Args:
        status: Filter by status - one of: pending, approved, posted, rejected
        limit: Number of items to fetch (1-20)
    """
    global _db_session, _account_id
    from .keyword_tools import _db_session, _account_id

    if not _account_id:
        return {"success": False, "error": "No Twitter account linked.", "items": []}

    limit = max(1, min(20, limit))

    result = await _db_session.execute(
        text("""
            SELECT
                eq.id, eq.status, eq.draft_reply, eq.edited_reply, eq.priority, eq.created_at,
                dt.author_username, dt.author_followers, dt.content, dt.tweet_url
            FROM engagement_queue eq
            LEFT JOIN discovered_tweets dt ON eq.discovered_tweet_id = dt.id
            WHERE eq.account_id = :account_id AND eq.status = :status
            ORDER BY eq.created_at DESC
            LIMIT :limit
        """),
        {"account_id": _account_id, "status": status, "limit": limit}
    )
    rows = result.fetchall()

    items = []
    for r in rows:
        items.append({
            "id": r[0],
            "status": r[1],
            "draft_reply": r[2],
            "edited_reply": r[3],
            "priority": r[4],
            "created_at": str(r[5]) if r[5] else None,
            "tweet": {
                "author": r[6],
                "followers": r[7],
                "content": r[8],
                "url": r[9],
            } if r[6] else None
        })

    return {
        "success": True,
        "count": len(items),
        "status": status,
        "items": items
    }


@tool
async def edit_queue_reply(queue_id: str, new_reply: str) -> dict:
    """Edit the draft reply text for a queue item.

    Args:
        queue_id: The ID of the queue item
        new_reply: The new reply text (max 280 chars)
    """
    global _db_session, _account_id
    from .keyword_tools import _db_session, _account_id

    if not _account_id:
        return {"success": False, "error": "No Twitter account linked."}

    if len(new_reply) > 280:
        return {"success": False, "error": "Reply must be 280 characters or less."}

    result = await _db_session.execute(
        text("SELECT draft_reply FROM engagement_queue WHERE id = :id AND account_id = :account_id"),
        {"id": queue_id, "account_id": _account_id}
    )
    row = result.fetchone()
    if not row:
        return {"success": False, "error": "Queue item not found."}

    await _db_session.execute(
        text("UPDATE engagement_queue SET edited_reply = :new_reply, updated_at = NOW() WHERE id = :id"),
        {"id": queue_id, "new_reply": new_reply}
    )
    await _db_session.commit()

    return {
        "success": True,
        "message": "Reply updated. It will still need your approval before posting.",
        "previous_reply": row[0],
        "new_reply": new_reply
    }


@tool
async def reject_queue_item(queue_id: str, reason: str = "Rejected via chat") -> dict:
    """Remove an item from the queue (reject the draft reply).

    Args:
        queue_id: The ID of the queue item to reject
        reason: Optional reason for rejection
    """
    global _db_session, _account_id
    from .keyword_tools import _db_session, _account_id

    if not _account_id:
        return {"success": False, "error": "No Twitter account linked."}

    result = await _db_session.execute(
        text("SELECT discovered_tweet_id FROM engagement_queue WHERE id = :id AND account_id = :account_id"),
        {"id": queue_id, "account_id": _account_id}
    )
    row = result.fetchone()
    if not row:
        return {"success": False, "error": "Queue item not found."}

    # Update queue item
    await _db_session.execute(
        text("UPDATE engagement_queue SET status = 'rejected', failure_reason = :reason, updated_at = NOW() WHERE id = :id"),
        {"id": queue_id, "reason": reason}
    )

    # Update discovered tweet
    if row[0]:
        await _db_session.execute(
            text("UPDATE discovered_tweets SET status = 'skipped' WHERE id = :id"),
            {"id": row[0]}
        )

    await _db_session.commit()

    return {"success": True, "message": "Reply rejected and removed from queue."}
