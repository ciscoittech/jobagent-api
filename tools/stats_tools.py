from langchain_core.tools import tool
from sqlalchemy import text


@tool
async def get_stats() -> dict:
    """Get overall engagement statistics including keywords, queue, and discovered tweets."""
    from .keyword_tools import _db_session, _account_id

    if not _account_id:
        return {"success": False, "error": "No Twitter account linked."}

    # Get keyword stats
    kw_result = await _db_session.execute(
        text("SELECT COUNT(*), SUM(CASE WHEN is_active THEN 1 ELSE 0 END) FROM engagement_keywords WHERE account_id = :account_id"),
        {"account_id": _account_id}
    )
    kw_row = kw_result.fetchone()
    total_keywords = kw_row[0] or 0
    active_keywords = kw_row[1] or 0

    # Get queue stats
    queue_result = await _db_session.execute(
        text("""
            SELECT status, COUNT(*)
            FROM engagement_queue
            WHERE account_id = :account_id
            GROUP BY status
        """),
        {"account_id": _account_id}
    )
    queue_counts = {row[0]: row[1] for row in queue_result.fetchall()}
    pending = queue_counts.get("pending", 0)
    approved = queue_counts.get("approved", 0)
    posted = queue_counts.get("posted", 0)

    # Get discovered count
    disc_result = await _db_session.execute(
        text("""
            SELECT COUNT(*)
            FROM discovered_tweets dt
            JOIN engagement_keywords ek ON dt.keyword_id = ek.id
            WHERE ek.account_id = :account_id AND dt.status = 'discovered'
        """),
        {"account_id": _account_id}
    )
    discovered = disc_result.fetchone()[0] or 0

    return {
        "success": True,
        "stats": {
            "keywords": {"total": total_keywords, "active": active_keywords},
            "queue": {"pending": pending, "approved": approved, "posted": posted},
            "discovered": discovered
        },
        "summary": f"You have {active_keywords} active keywords, {pending} replies pending review, and {discovered} new tweets discovered."
    }


@tool
async def get_discoveries(limit: int = 5) -> dict:
    """Get recently discovered tweets that match your keywords.

    Args:
        limit: Number of tweets to fetch (1-20)
    """
    from .keyword_tools import _db_session, _account_id

    if not _account_id:
        return {"success": False, "error": "No Twitter account linked.", "tweets": []}

    limit = max(1, min(20, limit))

    result = await _db_session.execute(
        text("""
            SELECT dt.id, dt.author_username, dt.author_followers, dt.content, dt.tweet_url, dt.posted_at
            FROM discovered_tweets dt
            JOIN engagement_keywords ek ON dt.keyword_id = ek.id
            WHERE ek.account_id = :account_id AND dt.status = 'discovered'
            ORDER BY dt.discovered_at DESC
            LIMIT :limit
        """),
        {"account_id": _account_id, "limit": limit}
    )
    rows = result.fetchall()

    tweets = [
        {
            "id": r[0],
            "author": r[1],
            "followers": r[2],
            "content": r[3],
            "url": r[4],
            "posted_at": str(r[5]) if r[5] else None
        }
        for r in rows
    ]

    return {
        "success": True,
        "count": len(tweets),
        "tweets": tweets
    }
