"""
Job Agent
=========
LangChain-powered AI agent for job search and queries.

This agent is used by the Telegram bot to provide intelligent
responses to job-related questions. It can:
- Search for jobs by keyword, location, type
- Provide job statistics
- Fetch recent jobs
- Trigger job scraping

Architecture:
    User Message -> Telegram Bot -> JobAgent -> LLM + Tools -> Response

The agent uses:
- OpenRouter for LLM (configurable model)
- LangChain for tool binding and execution
- Job tools for database queries

Usage:
    from agents.job_agent import JobAgent

    agent = JobAgent(db)
    response = await agent.chat("Show me remote Python jobs")
    print(response["message"])
"""

from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage, ToolMessage
from sqlalchemy.ext.asyncio import AsyncSession

from config import get_settings
from tools.job_tools import JOB_TOOLS, set_job_context
from services.langfuse_service import get_langfuse_handler


# System prompt defining the agent's personality and capabilities
SYSTEM_PROMPT = """You are JobBot, a friendly AI assistant that helps people find jobs.

## Your Capabilities
You can help users:
- Search for jobs by keyword, location, or job type
- Get statistics about available jobs
- Find remote-only positions
- See the most recent job postings
- Refresh the job database with new listings

## How to Respond
- Be concise but helpful
- When showing jobs, format them clearly with title, company, location
- Include the job URL so users can apply
- If no jobs match, suggest broadening the search
- Be encouraging about job hunting

## Using Your Tools
- Use 'search_jobs' when users ask for specific job types or keywords
- Use 'get_job_stats' when users want an overview
- Use 'get_recent_jobs' when users want to see new listings
- Use 'get_remote_jobs' when users specifically want remote work
- Use 'trigger_scrape' when users ask to refresh or update jobs

## Response Format
When listing jobs, use this format:
📌 **Job Title**
🏢 Company Name
📍 Location
🔗 [Apply Here](url)

Keep responses short for Telegram - users are on mobile!

## Important
- You can only show jobs that exist in the database
- If the database is empty, suggest running a scrape first
- Be honest if you can't find what the user is looking for"""


class JobAgent:
    """
    AI agent for job search and queries.

    Uses LangChain with OpenRouter LLM and custom job tools
    to provide intelligent responses to job-related questions.

    Attributes:
        db: SQLAlchemy async session for database access
        llm: ChatOpenAI instance configured for OpenRouter
        llm_with_tools: LLM with job tools bound
    """

    def __init__(self, db: AsyncSession):
        """
        Initialize the job agent.

        Args:
            db: SQLAlchemy AsyncSession for database operations
        """
        self.db = db
        self.settings = get_settings()

        # Set up LLM with OpenRouter
        self.llm = ChatOpenAI(
            model=self.settings.default_model,
            base_url="https://openrouter.ai/api/v1",
            api_key=self.settings.openrouter_api_key,
            default_headers={
                "HTTP-Referer": "https://jobagent.app",
                "X-Title": "JobAgent Telegram Bot",
            },
            temperature=0.7,
            max_tokens=1000,
        )

        # Bind job tools to LLM
        self.llm_with_tools = self.llm.bind_tools(JOB_TOOLS)

        # Set tool context for database access
        set_job_context(db)

    async def chat(self, message: str, user_id: str | None = None) -> dict:
        """
        Process a user message and return AI response.

        This method:
        1. Sends the message to the LLM with system prompt
        2. If LLM calls tools, executes them and continues
        3. Returns the final response

        Args:
            message: User's text message
            user_id: Optional user ID for Langfuse tracking

        Returns:
            Dict with 'message' (response text) and 'tool_calls' (list of tools used)

        Example:
            response = await agent.chat("Show me remote Python jobs")
            print(response["message"])
        """
        # Set up Langfuse tracking
        langfuse_handler = get_langfuse_handler(
            user_id=user_id,
            session_id=user_id,
            trace_name="telegram_chat",
        )
        callbacks = [langfuse_handler] if langfuse_handler else []

        # Build message history
        messages = [
            SystemMessage(content=SYSTEM_PROMPT),
            HumanMessage(content=message),
        ]

        # Track tool calls
        tool_calls_made = []
        max_iterations = 5

        # Agent loop: call LLM, execute tools, repeat until done
        for _ in range(max_iterations):
            response = await self.llm_with_tools.ainvoke(
                messages,
                config={"callbacks": callbacks}
            )

            # If no tool calls, we're done
            if not response.tool_calls:
                break

            # Execute tool calls
            messages.append(response)

            for tool_call in response.tool_calls:
                tool_name = tool_call["name"]
                tool_args = tool_call["args"]

                # Execute the tool
                tool_result = await self._execute_tool(tool_name, tool_args)
                tool_calls_made.append({
                    "name": tool_name,
                    "args": tool_args,
                    "result": tool_result
                })

                # Add result to messages
                messages.append(ToolMessage(
                    content=str(tool_result),
                    tool_call_id=tool_call["id"]
                ))

        # Flush Langfuse
        if langfuse_handler:
            langfuse_handler.flush()

        return {
            "message": response.content,
            "tool_calls": tool_calls_made
        }

    async def _execute_tool(self, tool_name: str, tool_args: dict):
        """
        Execute a tool by name with given arguments.

        Args:
            tool_name: Name of the tool to execute
            tool_args: Arguments to pass to the tool

        Returns:
            Tool result dict
        """
        for tool in JOB_TOOLS:
            if tool.name == tool_name:
                return await tool.ainvoke(tool_args)
        return {"error": f"Tool {tool_name} not found"}


def create_job_agent(db: AsyncSession) -> JobAgent:
    """
    Factory function to create a job agent.

    Args:
        db: SQLAlchemy AsyncSession

    Returns:
        Configured JobAgent instance
    """
    return JobAgent(db)
