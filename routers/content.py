from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage
import re

from config import get_settings
from services.langfuse_service import get_langfuse_handler

router = APIRouter()


class ContentRequest(BaseModel):
    type: str = "single"  # single, thread, engagement_reply
    topic: str
    tone: str = "educational"  # educational, promotional, conversational
    account: str | None = None
    context: str | None = None


class ContentResponse(BaseModel):
    content: str
    hashtags: list[str]
    suggested_media: str
    engagement_hooks: list[str]
    model_id: str


TYPE_GUIDANCE = {
    "thread": """Create a Twitter thread (3-5 tweets):
- First tweet must hook attention (question, bold statement, or surprising fact)
- Each tweet should be under 280 characters
- Number each tweet (1/, 2/, etc.)
- End with a call to action or question to drive replies""",

    "single": """Create a single tweet:
- Maximum 280 characters
- Include a hook in the first line
- End with engagement bait (question, call to action)""",

    "engagement_reply": """Create a reply to engage with someone:
- Be genuinely helpful or add value
- Keep it conversational
- Don't be salesy
- Maximum 280 characters""",
}

TONE_GUIDANCE = {
    "educational": "Teach something valuable. Use clear examples. Be helpful.",
    "promotional": "Highlight benefits. Create urgency. Include social proof elements.",
    "conversational": "Be casual and friendly. Use humor if appropriate. Ask questions.",
}

SYSTEM_PROMPT = """You are an expert Twitter content creator specializing in engagement optimization.

## Your Expertise
- Deep understanding of 2025 Twitter/X algorithm
- Proven techniques for viral content
- Community building through replies
- Thread structure mastery

## Algorithm Optimization (2025 Twitter/X)
- Replies are worth 27x a like for visibility
- Questions get more retweets
- Rich media (images/video) ranks higher
- External links are penalized (put in reply)
- First 60 minutes engagement is critical

## Output Format
Always return responses in this exact structure:

---CONTENT---
[Your tweet or thread content]

---HASHTAGS---
[2-4 relevant hashtags, comma-separated]

---MEDIA_TYPE---
[One of: image, video, poll, none]

---ENGAGEMENT_HOOKS---
[2-3 follow-up questions or comments to post as replies, one per line]

Important: Start directly with ---CONTENT---. No preamble."""


def parse_content_response(response: str) -> dict:
    """Parse the structured response"""
    sections = {}
    matches = re.findall(r'---([\w_]+)---\s*([\s\S]*?)(?=---\w+---|$)', response)
    for key, value in matches:
        sections[key.lower()] = value.strip()

    hashtags = [h.strip() for h in sections.get('hashtags', '').split(',') if h.strip()]
    engagement_hooks = [h.strip() for h in sections.get('engagement_hooks', '').split('\n') if h.strip()]

    media_type = sections.get('media_type', 'none').lower()
    valid_media = ['image', 'video', 'poll', 'none']
    suggested_media = media_type if media_type in valid_media else 'none'

    return {
        "content": sections.get('content', response),
        "hashtags": hashtags,
        "suggested_media": suggested_media,
        "engagement_hooks": engagement_hooks,
    }


@router.post("/agents/content", response_model=ContentResponse)
async def generate_content(request: ContentRequest):
    """Generate Twitter content (tweets, threads, replies)"""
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
            temperature=0.8,
            max_tokens=1000,
        )

        langfuse_handler = get_langfuse_handler(trace_name="generate_content")
        callbacks = [langfuse_handler] if langfuse_handler else []

        type_guidance = TYPE_GUIDANCE.get(request.type, TYPE_GUIDANCE["single"])
        tone_guidance = TONE_GUIDANCE.get(request.tone, TONE_GUIDANCE["educational"])

        user_prompt = f"""## Task
{type_guidance}

## Topic
{request.topic}

## Tone
{tone_guidance}

{f'## Account: @{request.account}' if request.account else ''}
{f'## Additional Context\n{request.context}' if request.context else ''}"""

        messages = [
            SystemMessage(content=SYSTEM_PROMPT),
            HumanMessage(content=user_prompt)
        ]

        response = await llm.ainvoke(messages, config={"callbacks": callbacks})

        if langfuse_handler:
            langfuse_handler.flush()

        parsed = parse_content_response(response.content)

        return ContentResponse(
            content=parsed["content"],
            hashtags=parsed["hashtags"],
            suggested_media=parsed["suggested_media"],
            engagement_hooks=parsed["engagement_hooks"],
            model_id=settings.default_model
        )
    except Exception as e:
        print(f"Error generating content: {e}")  # Log full error server-side
        raise HTTPException(status_code=500, detail="Failed to generate content")
