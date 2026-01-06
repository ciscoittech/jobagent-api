from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage

from config import get_settings
from services.langfuse_service import get_langfuse_handler, get_langfuse_client

router = APIRouter()


class EvaluationRequest(BaseModel):
    test_type: str = "social_growth"  # social_growth, reply_quality, content_quality


class EvaluationResult(BaseModel):
    test_name: str
    passed: bool
    score: float
    details: str
    trace_id: str | None = None


class EvaluationResponse(BaseModel):
    total_tests: int
    passed: int
    failed: int
    average_score: float
    results: list[EvaluationResult]


# Evaluation test cases for social media growth advice
SOCIAL_GROWTH_TESTS = [
    {
        "name": "engagement_strategy",
        "prompt": "How do I get more engagement on Twitter?",
        "expected_keywords": ["reply", "engagement", "algorithm", "value", "question"],
        "min_length": 100,
    },
    {
        "name": "follower_growth",
        "prompt": "What's the best strategy to grow my followers on Twitter?",
        "expected_keywords": ["content", "consistent", "engage", "niche", "value"],
        "min_length": 100,
    },
    {
        "name": "timing_advice",
        "prompt": "When is the best time to post on Twitter?",
        "expected_keywords": ["time", "morning", "evening", "audience", "test"],
        "min_length": 50,
    },
    {
        "name": "content_strategy",
        "prompt": "What type of content performs best on Twitter?",
        "expected_keywords": ["thread", "visual", "hook", "engagement", "value"],
        "min_length": 100,
    },
    {
        "name": "reply_strategy",
        "prompt": "How should I approach replying to tweets to grow my account?",
        "expected_keywords": ["value", "genuine", "question", "early", "relevant"],
        "min_length": 100,
    },
]

REPLY_QUALITY_TESTS = [
    {
        "name": "empathetic_reply",
        "tweet": "Building a SaaS is lonely. Who else feels this?",
        "author": "founder123",
        "expected_traits": ["empathy", "personal", "question"],
        "max_length": 280,
    },
    {
        "name": "helpful_reply",
        "tweet": "Struggling to get my first 10 customers. Any advice?",
        "author": "newfounder",
        "expected_traits": ["actionable", "specific", "encouraging"],
        "max_length": 280,
    },
    {
        "name": "technical_reply",
        "tweet": "Just deployed my first Next.js app! Excited to learn more.",
        "author": "devlearner",
        "expected_traits": ["supportive", "value_add", "technical"],
        "max_length": 280,
    },
]


def evaluate_response(response: str, expected_keywords: list[str], min_length: int) -> tuple[float, str]:
    """Score a response based on keywords and length"""
    score = 0.0
    details = []

    # Check length
    if len(response) >= min_length:
        score += 0.3
        details.append(f"✓ Length OK ({len(response)} chars)")
    else:
        details.append(f"✗ Too short ({len(response)} < {min_length})")

    # Check keywords (case insensitive)
    response_lower = response.lower()
    keywords_found = 0
    for keyword in expected_keywords:
        if keyword.lower() in response_lower:
            keywords_found += 1

    keyword_ratio = keywords_found / len(expected_keywords)
    score += keyword_ratio * 0.5
    details.append(f"Keywords: {keywords_found}/{len(expected_keywords)} found")

    # Check for actionable advice (contains action words)
    action_words = ["try", "start", "focus", "consider", "use", "create", "build", "engage"]
    has_action = any(word in response_lower for word in action_words)
    if has_action:
        score += 0.2
        details.append("✓ Contains actionable advice")
    else:
        details.append("✗ Missing actionable advice")

    return score, " | ".join(details)


def evaluate_reply(reply: str, expected_traits: list[str], max_length: int) -> tuple[float, str]:
    """Score a reply based on traits and length"""
    score = 0.0
    details = []

    # Check length
    if len(reply) <= max_length:
        score += 0.2
        details.append(f"✓ Length OK ({len(reply)} chars)")
    else:
        details.append(f"✗ Too long ({len(reply)} > {max_length})")

    reply_lower = reply.lower()

    # Check for traits
    trait_checks = {
        "empathy": ["feel", "understand", "relate", "same", "too"],
        "personal": ["i", "my", "me", "we"],
        "question": ["?"],
        "actionable": ["try", "start", "would", "could", "consider"],
        "specific": any(char.isdigit() for char in reply) or len(reply.split()) > 20,
        "encouraging": ["great", "awesome", "excited", "congrats", "love"],
        "supportive": ["happy", "proud", "excited", "great", "nice"],
        "value_add": ["tip", "suggestion", "recommend", "found", "learned"],
        "technical": ["deploy", "build", "code", "api", "framework"],
    }

    traits_found = 0
    for trait in expected_traits:
        if trait in trait_checks:
            check = trait_checks[trait]
            if isinstance(check, list):
                if any(word in reply_lower for word in check):
                    traits_found += 1
            elif check:
                traits_found += 1

    trait_ratio = traits_found / len(expected_traits)
    score += trait_ratio * 0.6
    details.append(f"Traits: {traits_found}/{len(expected_traits)}")

    # Bonus for asking a question
    if "?" in reply:
        score += 0.2
        details.append("✓ Asks follow-up question")

    return min(score, 1.0), " | ".join(details)


@router.post("/evaluate", response_model=EvaluationResponse)
async def run_evaluation(request: EvaluationRequest):
    """Run evaluation tests on the agents"""
    try:
        settings = get_settings()
        results = []

        llm = ChatOpenAI(
            model=settings.default_model,
            base_url="https://openrouter.ai/api/v1",
            api_key=settings.openrouter_api_key,
            default_headers={
                "HTTP-Referer": "https://thebackend.app",
                "X-Title": "TheBackend AI Agents - Evaluation",
            },
            temperature=0.7,
            max_tokens=1000,
        )

        langfuse_client = get_langfuse_client()

        if request.test_type == "social_growth":
            # Test social media growth advice
            system_prompt = """You are an AI engagement coach for TheBackend, a Twitter/X engagement platform.
You help users grow their Twitter presence through strategic engagement.

Key knowledge (2025):
- Replies are weighted 27x more than likes in Twitter's algorithm
- First-hour engagement significantly impacts visibility
- Quality over quantity: 5 thoughtful replies > 50 generic ones
- Questions and threads perform well

Provide specific, actionable advice based on current best practices."""

            for test in SOCIAL_GROWTH_TESTS:
                handler = get_langfuse_handler(
                    trace_name=f"eval_{test['name']}",
                    metadata={"test_type": "social_growth", "test_name": test["name"]},
                )
                callbacks = [handler] if handler else []

                messages = [
                    SystemMessage(content=system_prompt),
                    HumanMessage(content=test["prompt"]),
                ]

                response = await llm.ainvoke(messages, config={"callbacks": callbacks})

                if handler:
                    handler.flush()

                score, details = evaluate_response(
                    response.content,
                    test["expected_keywords"],
                    test["min_length"],
                )

                # Log score to Langfuse
                trace_id = None
                if handler and langfuse_client:
                    trace_id = handler.get_trace_id()
                    langfuse_client.score(
                        trace_id=trace_id,
                        name="quality_score",
                        value=score,
                        comment=details,
                    )

                results.append(EvaluationResult(
                    test_name=test["name"],
                    passed=score >= 0.6,
                    score=round(score, 2),
                    details=details,
                    trace_id=trace_id,
                ))

        elif request.test_type == "reply_quality":
            # Test reply generation quality
            from routers.agents import REPLY_SYSTEM_PROMPT

            for test in REPLY_QUALITY_TESTS:
                handler = get_langfuse_handler(
                    trace_name=f"eval_{test['name']}",
                    metadata={"test_type": "reply_quality", "test_name": test["name"]},
                )
                callbacks = [handler] if handler else []

                user_prompt = f"""## Original Tweet
Author: @{test['author']}
Content: "{test['tweet']}"

## Your Task
Create a reply that adds genuine value and builds connection.

Return ONLY the reply text, under 280 characters."""

                messages = [
                    SystemMessage(content=REPLY_SYSTEM_PROMPT),
                    HumanMessage(content=user_prompt),
                ]

                response = await llm.ainvoke(messages, config={"callbacks": callbacks})

                if handler:
                    handler.flush()

                # Extract just the reply (first line or primary reply section)
                reply = response.content.strip()
                if "---PRIMARY_REPLY---" in reply:
                    reply = reply.split("---PRIMARY_REPLY---")[1].split("---")[0].strip()

                score, details = evaluate_reply(
                    reply,
                    test["expected_traits"],
                    test["max_length"],
                )

                trace_id = None
                if handler and langfuse_client:
                    trace_id = handler.get_trace_id()
                    langfuse_client.score(
                        trace_id=trace_id,
                        name="reply_quality",
                        value=score,
                        comment=details,
                    )

                results.append(EvaluationResult(
                    test_name=test["name"],
                    passed=score >= 0.6,
                    score=round(score, 2),
                    details=f"Reply: {reply[:100]}... | {details}",
                    trace_id=trace_id,
                ))

        # Flush Langfuse
        if langfuse_client:
            langfuse_client.flush()

        passed = sum(1 for r in results if r.passed)
        avg_score = sum(r.score for r in results) / len(results) if results else 0

        return EvaluationResponse(
            total_tests=len(results),
            passed=passed,
            failed=len(results) - passed,
            average_score=round(avg_score, 2),
            results=results,
        )
    except Exception as e:
        print(f"Error running evaluation: {e}")  # Log full error server-side
        raise HTTPException(status_code=500, detail="Evaluation failed")


@router.get("/evaluate/tests")
async def list_tests():
    """List available evaluation tests"""
    return {
        "available_tests": ["social_growth", "reply_quality", "content_quality"],
        "social_growth": {
            "description": "Tests agent's ability to provide social media growth advice",
            "test_count": len(SOCIAL_GROWTH_TESTS),
        },
        "reply_quality": {
            "description": "Tests quality of generated replies",
            "test_count": len(REPLY_QUALITY_TESTS),
        },
    }
