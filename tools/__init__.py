from .keyword_tools import (
    add_keyword,
    remove_keyword,
    toggle_keyword,
    get_keywords,
)
from .queue_tools import (
    get_queue_items,
    edit_queue_reply,
    reject_queue_item,
)
from .stats_tools import (
    get_stats,
    get_discoveries,
)
from .job_tools import (
    search_jobs,
    get_job_stats,
    get_recent_jobs,
    get_remote_jobs,
    trigger_scrape,
    JOB_TOOLS,
    set_job_context,
)

# All tools for chat agent (legacy TheBackend tools)
ALL_TOOLS = [
    add_keyword,
    remove_keyword,
    toggle_keyword,
    get_keywords,
    get_queue_items,
    edit_queue_reply,
    reject_queue_item,
    get_stats,
    get_discoveries,
]

__all__ = [
    # Legacy tools
    "add_keyword",
    "remove_keyword",
    "toggle_keyword",
    "get_keywords",
    "get_queue_items",
    "edit_queue_reply",
    "reject_queue_item",
    "get_stats",
    "get_discoveries",
    "ALL_TOOLS",
    # Job tools
    "search_jobs",
    "get_job_stats",
    "get_recent_jobs",
    "get_remote_jobs",
    "trigger_scrape",
    "JOB_TOOLS",
    "set_job_context",
]
