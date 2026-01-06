from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage

from db.connection import get_db
from config import get_settings
from services.langfuse_service import get_langfuse_handler

router = APIRouter()


class ReplyRequest(BaseModel):
    tweet_content: str
    tweet_author: str
    tweet_author_followers: int | None = None
    keyword: str = ""
    tone: str = "helpful"  # professional, friendly, helpful, witty


class ReplyResponse(BaseModel):
    reply: str
    alternative_replies: list[str]
    engagement_tips: list[str]
    model_id: str


TONE_GUIDANCE = {
    "professional": "Be professional and authoritative. Share expertise without being condescending.",
    "friendly": "Be warm and approachable. Use casual language. Make a personal connection.",
    "helpful": "Focus on providing value. Answer questions thoroughly. Be genuinely helpful.",
    "witty": "Be clever and entertaining. Use humor appropriately. Keep it light but valuable.",
}

REPLY_SYSTEM_PROMPT = """You are a Twitter engagement expert. Generate replies that add genuine value and build connections.

## Twitter Reply Best Practices (2025)
- Replies are worth 27x a like for visibility
- Add genuine value - don't just agree
- Ask thoughtful follow-up questions
- Share relevant experience or insight
- Keep under 280 characters
- Don't be promotional or salesy
- Don't include links (they hurt visibility)

## Output Format
Return responses in this exact structure:

---PRIMARY_REPLY---
[Your best reply, under 280 characters]

---ALTERNATIVE_1---
[A different approach, under 280 characters]

---ALTERNATIVE_2---
[Another variation, under 280 characters]

---ENGAGEMENT_TIPS---
[2-3 tips for maximizing engagement, one per line]

Start directly with ---PRIMARY_REPLY---. No preamble."""


def parse_reply_response(response: str) -> dict:
    """Parse the structured response"""
    sections = {}
    import re
    matches = re.findall(r'---([\w_]+)---\s*([\s\S]*?)(?=---\w+---|$)', response)
    for key, value in matches:
        sections[key.lower()] = value.strip()

    alternatives = [
        sections.get('alternative_1', ''),
        sections.get('alternative_2', '')
    ]
    alternatives = [a for a in alternatives if a]

    tips = sections.get('engagement_tips', '').split('\n')
    tips = [t.strip() for t in tips if t.strip()]

    return {
        "reply": sections.get('primary_reply', response[:280]),
        "alternative_replies": alternatives,
        "engagement_tips": tips
    }


@router.post("/agents/reply", response_model=ReplyResponse)
async def generate_reply(request: ReplyRequest, db: AsyncSession = Depends(get_db)):
    """Generate a reply to a tweet"""
    try:
        settings = get_settings()

        llm = ChatOpenAI(
            model=settings.default_model,
            base_url="https://openrouter.ai/api/v1",
            api_key=settings.openrouter_api_key,
            default_headers={
                "HTTP-Referer": "https://thebackend.app",
                "X-Title": "TheBackend AI Agents",
            },
            temperature=0.85,
            max_tokens=800,
        )

        langfuse_handler = get_langfuse_handler(trace_name="generate_reply")
        callbacks = [langfuse_handler] if langfuse_handler else []

        tone_guidance = TONE_GUIDANCE.get(request.tone, TONE_GUIDANCE["helpful"])

        follower_context = ""
        if request.tweet_author_followers:
            follower_context = f"\nAuthor has {request.tweet_author_followers:,} followers."

        user_prompt = f"""## Original Tweet
Author: @{request.tweet_author}{follower_context}
Content: "{request.tweet_content}"

## Context
- This tweet matched keyword: "{request.keyword}"

## Tone
{tone_guidance}

## Your Task
Create a reply that:
1. Acknowledges or builds on their point
2. Adds your own insight or experience
3. Invites further conversation (optional question)
4. Feels natural, not templated"""

        messages = [
            SystemMessage(content=REPLY_SYSTEM_PROMPT),
            HumanMessage(content=user_prompt)
        ]

        response = await llm.ainvoke(messages, config={"callbacks": callbacks})

        if langfuse_handler:
            langfuse_handler.flush()

        parsed = parse_reply_response(response.content)

        return ReplyResponse(
            reply=parsed["reply"],
            alternative_replies=parsed["alternative_replies"],
            engagement_tips=parsed["engagement_tips"],
            model_id=settings.default_model
        )

    except Exception as e:
        print(f"Error generating reply: {e}")  # Log full error server-side
        raise HTTPException(status_code=500, detail="Failed to generate reply")
