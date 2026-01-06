"""
Routers Package
===============
FastAPI routers for all API endpoints.

Each router handles a specific domain:
- health: Health check endpoints (/health)
- jobs: Job aggregation and search (/api/v1/jobs/*)
- scraper: Job scraping endpoints (/api/v1/scraper/*)
- telegram: Telegram bot webhook (/api/v1/telegram/*)
- chat: Legacy chat endpoints
- agents: Legacy agents endpoints
- content: Legacy content endpoints
- evaluate: Legacy evaluate endpoints
"""

from . import chat, health, agents, content, evaluate, jobs, scraper, telegram

__all__ = ["chat", "health", "agents", "content", "evaluate", "jobs", "scraper", "telegram"]
