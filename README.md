# JobAgent API

A FastAPI-based job aggregator with Telegram bot integration and AI-powered job search.

## Features

- **Job Aggregation**: Scrapes jobs from multiple sources (Arbeitnow, RemoteOK)
- **Telegram Bot**: Natural language job search via Telegram
- **AI Agent**: LangChain-powered agent for intelligent job queries
- **Salary Data**: Many jobs include salary information
- **Auto HTTPS**: Caddy reverse proxy with automatic Let's Encrypt

## Stack

- **Backend**: FastAPI (Python 3.12)
- **Database**: SQLite with async support (aiosqlite)
- **LLM**: OpenRouter (configurable models)
- **Bot**: python-telegram-bot
- **Deployment**: Docker + Caddy

## Quick Start

```bash
# Clone
git clone https://github.com/yourusername/jobagent-api.git
cd jobagent-api

# Setup
cp .env.production.example .env
# Edit .env with your API keys

# Run with Docker
docker compose -f docker-compose.prod.yml up -d

# Scrape jobs
curl -X POST http://localhost:8001/api/v1/scraper/all
```

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/health` | GET | Health check |
| `/api/v1/jobs` | GET | Search jobs |
| `/api/v1/scraper/arbeitnow` | POST | Scrape European jobs |
| `/api/v1/scraper/remoteok` | POST | Scrape US/remote jobs |
| `/api/v1/telegram/webhook` | POST | Telegram webhook |

## Environment Variables

See `.env.production.example` for required configuration.

## License

MIT
