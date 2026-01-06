from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text

from db.connection import get_db
from agents.chat_agent import create_chat_agent

router = APIRouter()


class Message(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    messages: list[Message]
    user_id: str | None = None
    account_id: str | None = None


class ChatResponse(BaseModel):
    message: str
    tool_calls: list[dict] = []


@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest, db: AsyncSession = Depends(get_db)):
    """Main chat endpoint with tool calling"""
    try:
        # Get account_id if not provided but user_id is
        account_id = request.account_id
        if not account_id and request.user_id:
            result = await db.execute(
                text("SELECT id FROM twitter_accounts WHERE is_active = true LIMIT 1")
            )
            row = result.fetchone()
            account_id = row[0] if row else None

        # Create agent
        agent = create_chat_agent(db, account_id, request.user_id)

        # Process chat
        messages = [{"role": m.role, "content": m.content} for m in request.messages]
        response = await agent.chat(messages)

        return ChatResponse(
            message=response["message"],
            tool_calls=response["tool_calls"]
        )

    except Exception as e:
        print(f"Error in chat: {e}")  # Log full error server-side
        raise HTTPException(status_code=500, detail="Chat processing failed")


@router.post("/chat/stream")
async def chat_stream(request: ChatRequest, db: AsyncSession = Depends(get_db)):
    """Streaming chat endpoint"""
    # For now, just return the full response
    # TODO: Implement proper streaming with SSE
    try:
        account_id = request.account_id
        if not account_id and request.user_id:
            result = await db.execute(
                text("SELECT id FROM twitter_accounts WHERE is_active = true LIMIT 1")
            )
            row = result.fetchone()
            account_id = row[0] if row else None

        agent = create_chat_agent(db, account_id, request.user_id)
        messages = [{"role": m.role, "content": m.content} for m in request.messages]
        response = await agent.chat(messages)

        async def generate():
            yield response["message"]

        return StreamingResponse(generate(), media_type="text/plain")

    except Exception as e:
        print(f"Error in chat stream: {e}")  # Log full error server-side
        raise HTTPException(status_code=500, detail="Chat streaming failed")
