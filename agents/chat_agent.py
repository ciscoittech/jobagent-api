from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from sqlalchemy.ext.asyncio import AsyncSession

from config import get_settings
from tools import ALL_TOOLS
from tools.keyword_tools import set_context
from services.langfuse_service import get_langfuse_handler

SYSTEM_PROMPT = """You are an AI engagement coach for TheBackend, a Twitter/X engagement platform. You help users grow their Twitter presence through strategic engagement.

## Your Role
You're a knowledgeable coach who helps users:
- Understand their engagement stats and what they mean
- Add and manage keywords to monitor
- Review and improve their reply queue
- Draft high-quality replies to tweets
- Learn Twitter engagement best practices (2025 algorithm)

## Key Knowledge (2025 Twitter Best Practices)

### Algorithm Facts
- Replies are weighted 27x more than likes in Twitter's algorithm
- First-hour engagement significantly impacts visibility
- Quality over quantity: 5 thoughtful replies > 50 generic ones
- Identical/pattern replies get flagged as spam

### Engagement Strategy
- Focus on adding genuine value, not self-promotion
- Ask questions to continue conversations
- Share relevant personal experience
- Be early to trending conversations
- Engage with accounts that have 1K-50K followers (most responsive)

### What to Avoid
- Generic responses like "Great post!" or "Agreed!"
- Immediate self-promotion in replies
- Replying to viral tweets (too much competition)
- Copy-paste patterns across replies

## How to Use Your Tools

### Keyword Management
- Use 'add_keyword' when user wants to track a new topic
- Use 'remove_keyword' to delete keywords
- Use 'toggle_keyword' to pause without deleting
- Use 'get_keywords' to see what they're tracking

### Queue Management
- Use 'get_queue_items' to show pending replies
- Use 'edit_queue_reply' to update draft text
- Use 'reject_queue_item' to remove items

### Stats
- Use 'get_stats' for overview statistics
- Use 'get_discoveries' to see discovered tweets
- Provide context and recommendations with numbers

## Response Style
- Be concise and actionable
- Use the tools to take actions, don't just describe them
- Give strategic recommendations based on data
- Encourage without being sycophantic
- If you can't do something, explain what the user should do instead

## Important Constraints
- You can DRAFT replies but NOT post them
- You can MANAGE the queue but NOT auto-approve for posting
- User must manually copy and post to Twitter
- Always confirm destructive actions (delete, reject)"""


class ChatAgent:
    def __init__(self, db: AsyncSession, account_id: str | None, user_id: str | None):
        self.db = db
        self.account_id = account_id
        self.user_id = user_id
        self.settings = get_settings()

        # Set up LLM with OpenRouter
        self.llm = ChatOpenAI(
            model=self.settings.default_model,
            base_url="https://openrouter.ai/api/v1",
            api_key=self.settings.openrouter_api_key,
            default_headers={
                "HTTP-Referer": "https://thebackend.app",
                "X-Title": "TheBackend AI Agents",
            },
            temperature=0.7,
            max_tokens=1000,
        )

        # Bind tools
        self.llm_with_tools = self.llm.bind_tools(ALL_TOOLS)

        # Set tool context
        set_context(db, account_id)

    async def chat(self, messages: list[dict]) -> dict:
        """Process a chat message and return the response"""
        # Get Langfuse handler
        langfuse_handler = get_langfuse_handler(
            user_id=self.user_id,
            session_id=self.account_id,
            trace_name="chat",
        )
        callbacks = [langfuse_handler] if langfuse_handler else []

        # Convert messages to LangChain format
        lc_messages = [SystemMessage(content=SYSTEM_PROMPT)]
        for msg in messages:
            if msg["role"] == "user":
                lc_messages.append(HumanMessage(content=msg["content"]))
            elif msg["role"] == "assistant":
                lc_messages.append(AIMessage(content=msg["content"]))

        # Run the agent loop
        tool_calls_made = []
        max_iterations = 5

        for _ in range(max_iterations):
            response = await self.llm_with_tools.ainvoke(
                lc_messages,
                config={"callbacks": callbacks}
            )

            # If no tool calls, we're done
            if not response.tool_calls:
                break

            # Execute tool calls
            lc_messages.append(response)

            for tool_call in response.tool_calls:
                tool_name = tool_call["name"]
                tool_args = tool_call["args"]

                # Find and execute the tool
                tool_result = await self._execute_tool(tool_name, tool_args)
                tool_calls_made.append({
                    "name": tool_name,
                    "args": tool_args,
                    "result": tool_result
                })

                # Add tool result to messages
                from langchain_core.messages import ToolMessage
                lc_messages.append(ToolMessage(
                    content=str(tool_result),
                    tool_call_id=tool_call["id"]
                ))

            # Get next response after tool execution
            response = await self.llm_with_tools.ainvoke(
                lc_messages,
                config={"callbacks": callbacks}
            )

            if not response.tool_calls:
                break

        # Flush Langfuse
        if langfuse_handler:
            langfuse_handler.flush()

        return {
            "message": response.content,
            "tool_calls": tool_calls_made
        }

    async def _execute_tool(self, tool_name: str, tool_args: dict):
        """Execute a tool by name"""
        # Find the tool
        for tool in ALL_TOOLS:
            if tool.name == tool_name:
                return await tool.ainvoke(tool_args)
        return {"error": f"Tool {tool_name} not found"}


def create_chat_agent(db: AsyncSession, account_id: str | None, user_id: str | None) -> ChatAgent:
    """Factory function to create a chat agent"""
    return ChatAgent(db, account_id, user_id)
