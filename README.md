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
git clone https://github.com/ciscoittech/jobagent-api.git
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

---

## Architecture & Data Flow

### Current System Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              USER INTERACTION                                │
└─────────────────────────────────────────────────────────────────────────────┘
                                      │
                                      ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                            TELEGRAM BOT                                      │
│  ┌──────────────┐                                                           │
│  │ User Message │ ──► "Find me remote Python jobs with good salary"         │
│  └──────────────┘                                                           │
└─────────────────────────────────────────────────────────────────────────────┘
                                      │
                                      ▼ HTTPS Webhook
┌─────────────────────────────────────────────────────────────────────────────┐
│                              CADDY (Reverse Proxy)                          │
│                         Auto SSL via Let's Encrypt                          │
└─────────────────────────────────────────────────────────────────────────────┘
                                      │
                                      ▼ Port 8001
┌─────────────────────────────────────────────────────────────────────────────┐
│                              FASTAPI APPLICATION                            │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                      TELEGRAM ROUTER                                 │   │
│  │  /api/v1/telegram/webhook ──► Parse message ──► Call Agent          │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                      │                                      │
│                                      ▼                                      │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                         JOB AGENT (LangChain)                        │   │
│  │                                                                      │   │
│  │   User Query ──► LLM (OpenRouter) ──► Tool Selection ──► Execute    │   │
│  │                         │                    │                       │   │
│  │                         ▼                    ▼                       │   │
│  │              "I should search for      ┌──────────────┐             │   │
│  │               Python remote jobs"      │ search_jobs  │             │   │
│  │                                        │ get_job_stats│             │   │
│  │                                        └──────────────┘             │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                      │                                      │
│                                      ▼                                      │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                         JOB SERVICE                                  │   │
│  │   Query jobs from database with filters (location, salary, type)    │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                      │                                      │
└──────────────────────────────────────┼──────────────────────────────────────┘
                                       │
                                       ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                              SQLITE DATABASE                                 │
│                                                                             │
│   ┌───────────┐    ┌─────────────┐    ┌──────────────────┐                 │
│   │   jobs    │    │  companies  │    │ user_preferences │ (future)        │
│   ├───────────┤    ├─────────────┤    └──────────────────┘                 │
│   │ id        │    │ id          │                                          │
│   │ title     │    │ name        │                                          │
│   │ company   │    │ reliability │                                          │
│   │ location  │    │ job_count   │                                          │
│   │ salary_min│    └─────────────┘                                          │
│   │ salary_max│                                                             │
│   │ url       │                                                             │
│   │ source    │                                                             │
│   └───────────┘                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Job Scraping Data Flow

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           EXTERNAL JOB SOURCES                              │
│                                                                             │
│   ┌─────────────┐    ┌─────────────┐    ┌─────────────┐                    │
│   │  Arbeitnow  │    │  RemoteOK   │    │   Future    │                    │
│   │  (European) │    │ (US/Remote) │    │  (LinkedIn) │                    │
│   └──────┬──────┘    └──────┬──────┘    └─────────────┘                    │
│          │                  │                                               │
└──────────┼──────────────────┼───────────────────────────────────────────────┘
           │                  │
           ▼                  ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                              SCRAPERS                                        │
│                                                                             │
│   ┌─────────────────────┐    ┌─────────────────────┐                       │
│   │  ArbeitnowScraper   │    │   RemoteOKScraper   │                       │
│   │                     │    │                     │                       │
│   │  fetch_jobs()       │    │  fetch_jobs()       │                       │
│   │       │             │    │       │             │                       │
│   │       ▼             │    │       ▼             │                       │
│   │  _transform_job()   │    │  _transform_job()   │                       │
│   │  (raw → JobCreate)  │    │  (raw → JobCreate)  │                       │
│   └──────────┬──────────┘    └──────────┬──────────┘                       │
│              │                          │                                   │
└──────────────┼──────────────────────────┼───────────────────────────────────┘
               │                          │
               └────────────┬─────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                          SCRAPER SERVICE                                     │
│                                                                             │
│   ┌─────────────────────────────────────────────────────────────────────┐  │
│   │                         _save_jobs()                                 │  │
│   │                                                                      │  │
│   │   For each job:                                                      │  │
│   │   ┌────────────────┐     ┌─────────────────┐     ┌──────────────┐   │  │
│   │   │ Check URL exists│ ──► │ If new: INSERT  │ ──► │ Track stats  │   │  │
│   │   │ (deduplication) │     │ If dup: SKIP    │     │ new/dup/err  │   │  │
│   │   └────────────────┘     └─────────────────┘     └──────────────┘   │  │
│   └─────────────────────────────────────────────────────────────────────┘  │
│                                      │                                      │
└──────────────────────────────────────┼──────────────────────────────────────┘
                                       │
                                       ▼
                              ┌────────────────┐
                              │ ScrapeResult   │
                              │ ─────────────  │
                              │ source: str    │
                              │ total: 200     │
                              │ new: 150       │
                              │ duplicates: 50 │
                              │ errors: 0      │
                              └────────────────┘
```

### Future: Multi-Agent Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              ORCHESTRATOR AGENT                              │
│                     Coordinates all agents for complex tasks                 │
└─────────────────────────────────────────────────────────────────────────────┘
           │                    │                    │                    │
           ▼                    ▼                    ▼                    ▼
┌──────────────────┐ ┌──────────────────┐ ┌──────────────────┐ ┌──────────────┐
│ JOB DISCOVERY    │ │ USER INTENT      │ │ MATCHING         │ │ APPLICATION  │
│ AGENT            │ │ AGENT            │ │ AGENT            │ │ AGENT        │
│                  │ │                  │ │                  │ │              │
│ • Scrape sources │ │ • Parse queries  │ │ • Score jobs     │ │ • Cover      │
│ • Monitor APIs   │ │ • Track context  │ │ • Learn prefs    │ │   letters    │
│ • Auto-schedule  │ │ • Follow-ups     │ │ • Explain match  │ │ • Track apps │
└────────┬─────────┘ └────────┬─────────┘ └────────┬─────────┘ └──────┬───────┘
         │                    │                    │                   │
         ▼                    ▼                    ▼                   ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                              SHARED MEMORY                                   │
│                                                                             │
│   ┌─────────────┐    ┌─────────────┐    ┌─────────────┐                    │
│   │    Redis    │    │   Vector DB │    │  PostgreSQL │                    │
│   │  (session)  │    │ (embeddings)│    │  (history)  │                    │
│   └─────────────┘    └─────────────┘    └─────────────┘                    │
└─────────────────────────────────────────────────────────────────────────────┘
                                       │
                                       ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                              LANGFUSE                                        │
│                         Observability & Evaluation                           │
│                                                                             │
│   • Trace all agent decisions    • A/B test prompts                        │
│   • Measure latency & cost       • User satisfaction tracking              │
│   • Debug reasoning chains       • Model comparison                        │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Why Langfuse for Observability

### The Problem with LLM Applications

When building AI agents, debugging is hard:
- **Black box reasoning**: Why did the agent choose that tool?
- **Inconsistent outputs**: Same query, different results
- **Cost blindness**: Which queries are expensive?
- **No feedback loop**: How do we improve over time?

### Langfuse Benefits

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         LANGFUSE OBSERVABILITY                               │
└─────────────────────────────────────────────────────────────────────────────┘

1. TRACING - See exactly what the agent did
   ┌──────────────────────────────────────────────────────────────────────┐
   │ User: "Find Python jobs in NYC paying over $150k"                    │
   │   │                                                                  │
   │   ├── LLM Call #1 (gpt-4) - 0.8s, $0.02                            │
   │   │   └── "I should search for Python jobs with location NYC"       │
   │   │                                                                  │
   │   ├── Tool: search_jobs(keywords="Python", location="NYC") - 0.2s  │
   │   │   └── Found 45 jobs                                              │
   │   │                                                                  │
   │   ├── LLM Call #2 (gpt-4) - 0.5s, $0.01                            │
   │   │   └── "Filtering for salary > $150k"                            │
   │   │                                                                  │
   │   └── Response: "Found 12 Python jobs in NYC paying $150k+"         │
   └──────────────────────────────────────────────────────────────────────┘

2. COST TRACKING - Know exactly what you're spending
   ┌──────────────────────────────────────────────────────────────────────┐
   │ Daily Cost Breakdown:                                                │
   │   • GPT-4 calls: $12.50 (250 calls)                                 │
   │   • GPT-3.5 calls: $0.80 (400 calls)                                │
   │   • Embeddings: $0.05                                                │
   │   │                                                                  │
   │   Most expensive queries:                                            │
   │   1. "Explain all Python jobs" - $0.15 (too broad)                  │
   │   2. "Compare salaries across..." - $0.12                           │
   └──────────────────────────────────────────────────────────────────────┘

3. EVALUATION - Measure and improve quality
   ┌──────────────────────────────────────────────────────────────────────┐
   │ A/B Test Results:                                                    │
   │                                                                      │
   │   Prompt A: "You are a helpful job search assistant"                │
   │   Prompt B: "You are an expert recruiter helping find jobs"         │
   │                                                                      │
   │   Relevance Score:  A: 7.2/10  vs  B: 8.5/10  ✓ Winner             │
   │   User Satisfaction: A: 72%    vs  B: 85%     ✓ Winner             │
   │   Avg Response Time: A: 2.1s   vs  B: 2.3s   (acceptable)           │
   └──────────────────────────────────────────────────────────────────────┘

4. DEBUGGING - Find and fix issues
   ┌──────────────────────────────────────────────────────────────────────┐
   │ Error: User reported irrelevant results                              │
   │                                                                      │
   │ Trace shows:                                                         │
   │   • Query: "remote senior engineer"                                 │
   │   • Agent searched: "engineer" (dropped "remote" and "senior")      │
   │   • Root cause: Prompt didn't emphasize all keywords                │
   │   • Fix: Updated system prompt to preserve all search terms         │
   └──────────────────────────────────────────────────────────────────────┘
```

### Langfuse Integration Code

```python
from langfuse.callback import CallbackHandler

# Create handler with session tracking
langfuse_handler = CallbackHandler(
    user_id=telegram_user_id,
    session_id=conversation_id,
    tags=["telegram", "job-search"]
)

# Attach to agent
response = await agent.ainvoke(
    {"input": user_message},
    config={"callbacks": [langfuse_handler]}
)
```

### What We Gain

| Feature | Without Langfuse | With Langfuse |
|---------|------------------|---------------|
| Debug failed queries | Check logs manually | Click trace, see reasoning |
| Track costs | Sum API bills monthly | Real-time per-query costs |
| Improve prompts | Guess and hope | A/B test with metrics |
| User feedback | None | Thumbs up/down per response |
| Model comparison | Run both, compare manually | Side-by-side evaluation |

---

## Payment Gateway Integration

### Subscription Tiers

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           PRICING TIERS                                      │
└─────────────────────────────────────────────────────────────────────────────┘

┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐
│     FREE        │  │    PRO          │  │   ENTERPRISE    │
│     $0/mo       │  │    $9/mo        │  │   $29/mo        │
│                 │  │                 │  │                 │
│ • 50 searches   │  │ • Unlimited     │  │ • Everything    │
│ • Basic filters │  │ • Daily digest  │  │ • API access    │
│ • 7-day history │  │ • Bookmarks     │  │ • Priority      │
│ • Single source │  │ • All sources   │  │ • Dedicated     │
│                 │  │ • App tracker   │  │ • Custom agents │
└─────────────────┘  └─────────────────┘  └─────────────────┘
```

### Payment Flow Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                          PAYMENT FLOW                                        │
└─────────────────────────────────────────────────────────────────────────────┘

     User in Telegram                    Our Backend                   Stripe
           │                                  │                          │
           │  /upgrade                        │                          │
           ├─────────────────────────────────►│                          │
           │                                  │                          │
           │  ◄─── "Choose a plan" + buttons  │                          │
           │                                  │                          │
           │  Click "Pro - $9/mo"             │                          │
           ├─────────────────────────────────►│                          │
           │                                  │                          │
           │                                  │  Create Checkout Session │
           │                                  ├─────────────────────────►│
           │                                  │                          │
           │                                  │  ◄── Checkout URL        │
           │                                  │                          │
           │  ◄─── "Click to pay" link        │                          │
           │                                  │                          │
           │  Opens Stripe Checkout ──────────┼─────────────────────────►│
           │                                  │                          │
           │                        ┌─────────┴─────────┐                │
           │                        │  Stripe handles:  │                │
           │                        │  • Card input     │                │
           │                        │  • 3D Secure      │                │
           │                        │  • Fraud check    │                │
           │                        └─────────┬─────────┘                │
           │                                  │                          │
           │                                  │  Webhook: payment.success│
           │                                  │◄─────────────────────────┤
           │                                  │                          │
           │                          ┌───────┴───────┐                  │
           │                          │ Update user   │                  │
           │                          │ tier in DB    │                  │
           │                          └───────┬───────┘                  │
           │                                  │                          │
           │  ◄─── "Upgraded to Pro! 🎉"       │                          │
           │                                  │                          │
           ▼                                  ▼                          ▼
```

### Why Stripe?

| Feature | Benefit |
|---------|---------|
| **Telegram-friendly** | Works with payment links (no embedded UI needed) |
| **Global** | Supports 135+ currencies |
| **Secure** | PCI compliant, we never see card numbers |
| **Webhooks** | Real-time subscription status updates |
| **Billing Portal** | Users manage subscriptions themselves |

### Implementation Plan

```python
# Telegram command handler
@bot.command("upgrade")
async def upgrade(update, context):
    # Create Stripe checkout session
    session = stripe.checkout.Session.create(
        customer_email=get_user_email(update.effective_user.id),
        line_items=[{
            "price": "price_pro_monthly",
            "quantity": 1
        }],
        mode="subscription",
        success_url="https://jobs.example.com/success",
        cancel_url="https://jobs.example.com/cancel",
        metadata={"telegram_id": str(update.effective_user.id)}
    )

    # Send payment link
    await update.message.reply_text(
        f"💳 Upgrade to Pro for $9/mo\n\n"
        f"[Click here to pay]({session.url})",
        parse_mode="Markdown"
    )

# Stripe webhook handler
@router.post("/stripe/webhook")
async def stripe_webhook(request: Request):
    event = stripe.Webhook.construct_event(
        await request.body(),
        request.headers["stripe-signature"],
        STRIPE_WEBHOOK_SECRET
    )

    if event.type == "checkout.session.completed":
        telegram_id = event.data.object.metadata.telegram_id
        await upgrade_user_tier(telegram_id, "pro")
        await send_telegram_message(telegram_id, "🎉 Welcome to Pro!")
```

### Alternative: Telegram Stars

For smaller payments, Telegram's native Stars currency:

```python
# Send invoice via Telegram
await bot.send_invoice(
    chat_id=user_id,
    title="Pro Subscription",
    description="Unlimited job searches",
    payload="pro_monthly",
    provider_token="",  # Empty for Stars
    currency="XTR",  # Telegram Stars
    prices=[{"label": "Pro", "amount": 500}]  # 500 Stars ≈ $5
)
```

---

## Roadmap: Agentic Improvements

### Current Agent Architecture

The system currently uses a single LangChain agent with tools for:
- `search_jobs`: Query the job database
- `get_job_stats`: Get database statistics

### Phase 1: Multi-Agent System

**Job Discovery Agent**
- Autonomous job scraping on configurable schedules
- Self-healing: detect API failures and retry with backoff
- Source quality monitoring: track which sources have fresh, relevant jobs
- Automatic source discovery: find new job APIs to integrate

**User Intent Agent**
- Parse natural language queries with context awareness
- Remember conversation history for follow-up questions
- Infer unstated preferences from interaction patterns
- "Show me more like that last one" understanding

**Matching Agent**
- Score jobs against user preferences using embeddings
- Learn from user feedback (clicks, saves, ignores)
- Proactive suggestions: "I found 5 new jobs matching your Python criteria"
- Explain match reasoning: "This job matches because..."

### Phase 2: Autonomous Actions

**Application Assistant Agent**
- Auto-fill common application fields from user profile
- Draft personalized cover letters per job
- Track application deadlines and send reminders
- Follow up suggestions: "It's been 2 weeks, want me to draft a follow-up?"

**Research Agent**
- Scrape company information (Glassdoor, LinkedIn, news)
- Summarize company culture, benefits, growth trajectory
- Alert on red flags (layoffs, bad reviews, high turnover)
- Competitive salary analysis for negotiation

**Interview Prep Agent**
- Generate likely interview questions from job description
- Prepare STAR format examples from user's resume
- Mock interview mode with feedback
- Company-specific preparation (known interview styles)

### Phase 3: Agent Collaboration

**Orchestrator Agent**
- Coordinate multiple agents for complex workflows
- Example: "Help me apply to remote Python jobs paying $150k+"
  1. Matching Agent finds candidates
  2. Research Agent vets companies
  3. Application Assistant drafts materials
  4. User reviews and approves

**Memory & Learning System**
- Long-term memory of user preferences and outcomes
- Learn from success: which job types led to interviews?
- Adaptive ranking: improve recommendations over time
- Cross-user insights: "Users like you often prefer..."

### Phase 4: Proactive Intelligence

**Market Intelligence Agent**
- Monitor job market trends in real-time
- Alert on emerging opportunities: "Remote Rust jobs up 40% this month"
- Salary trend analysis: "Python salaries increasing in your area"
- Skills gap analysis: "Adding Kubernetes could increase matches by 30%"

**Timing Optimization Agent**
- Learn best times to apply (day of week, time of day)
- Track job posting freshness (first 24 hours most important)
- Alert on high-priority jobs immediately
- Batch low-priority suggestions for daily digest

---

## Contributing

Contributions welcome! Please open an issue first to discuss proposed changes.

## License

MIT
