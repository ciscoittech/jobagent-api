"""
Telegram Bot Service
====================
Handles Telegram bot operations including message processing.

This service provides:
- Message handling with AI-powered responses
- Bot initialization and webhook management
- Command handling (/start, /help, /jobs, etc.)

Architecture:
    Telegram Webhook -> Router -> TelegramService -> JobAgent -> Response

The service uses:
- python-telegram-bot for Telegram API
- JobAgent for AI-powered responses
- AsyncSession for database access

Usage:
    from services.telegram_service import TelegramService

    service = TelegramService(db)
    response = await service.handle_message(user_id, text)
"""

from telegram import Bot, Update
from telegram.constants import ParseMode
from sqlalchemy.ext.asyncio import AsyncSession

from config import get_settings
from agents.job_agent import create_job_agent


class TelegramService:
    """
    Service for handling Telegram bot operations.

    Processes incoming messages, routes commands, and
    generates AI-powered responses using JobAgent.

    Attributes:
        db: SQLAlchemy async session
        bot: Telegram Bot instance
        settings: Application settings
    """

    def __init__(self, db: AsyncSession):
        """
        Initialize the Telegram service.

        Args:
            db: SQLAlchemy AsyncSession for database operations
        """
        self.db = db
        self.settings = get_settings()

        # Initialize bot if token is configured
        if self.settings.telegram_bot_token:
            self.bot = Bot(token=self.settings.telegram_bot_token)
        else:
            self.bot = None

    async def handle_update(self, update_data: dict) -> str | None:
        """
        Handle an incoming Telegram update (webhook payload).

        This is the main entry point for processing Telegram updates.
        It parses the update, extracts the message, and generates a response.

        Args:
            update_data: Raw update dict from Telegram webhook

        Returns:
            Response message text, or None if no response needed
        """
        update = Update.de_json(update_data, self.bot)

        # Only handle text messages
        if not update.message or not update.message.text:
            return None

        user_id = str(update.message.from_user.id)
        chat_id = update.message.chat_id
        text = update.message.text

        # Check for commands
        if text.startswith("/"):
            response = await self._handle_command(text, user_id)
        else:
            response = await self._handle_message(text, user_id)

        # Send response if we have one
        if response and self.bot:
            await self.bot.send_message(
                chat_id=chat_id,
                text=response,
                parse_mode=ParseMode.MARKDOWN,
            )

        return response

    async def _handle_command(self, command: str, user_id: str) -> str:
        """
        Handle a bot command (messages starting with /).

        Supported commands:
        - /start: Welcome message
        - /help: Show available commands
        - /jobs: Show recent jobs
        - /remote: Show remote jobs
        - /stats: Show job statistics
        - /scrape: Trigger job scraping

        Args:
            command: Command string (e.g., "/start")
            user_id: Telegram user ID

        Returns:
            Response message text
        """
        cmd = command.split()[0].lower()
        args = command[len(cmd):].strip()

        if cmd == "/start":
            return self._get_welcome_message()

        elif cmd == "/help":
            return self._get_help_message()

        elif cmd == "/jobs":
            # Treat as a search query
            query = args if args else "Show me recent jobs"
            return await self._handle_message(query, user_id)

        elif cmd == "/remote":
            query = f"Show me remote jobs {args}".strip()
            return await self._handle_message(query, user_id)

        elif cmd == "/stats":
            return await self._handle_message("What are the job statistics?", user_id)

        elif cmd == "/scrape":
            return await self._handle_message("Please refresh the job listings", user_id)

        else:
            return f"Unknown command: {cmd}\n\nUse /help to see available commands."

    async def _handle_message(self, text: str, user_id: str) -> str:
        """
        Handle a regular text message using the AI agent.

        Args:
            text: User's message text
            user_id: Telegram user ID

        Returns:
            AI-generated response
        """
        try:
            # Create job agent and get response
            agent = create_job_agent(self.db)
            result = await agent.chat(text, user_id=user_id)
            return result["message"]

        except Exception as e:
            # Log error and return friendly message
            print(f"Error handling message: {e}")
            return (
                "Sorry, I encountered an error processing your request. "
                "Please try again or use /help for available commands."
            )

    def _get_welcome_message(self) -> str:
        """Get the welcome message for /start command."""
        return """👋 **Welcome to JobBot!**

I'm your AI-powered job hunting assistant. I can help you:

🔍 **Search for jobs** - Just tell me what you're looking for
📊 **Get statistics** - See what jobs are available
🌍 **Find remote work** - I'll filter for remote positions
🔄 **Refresh listings** - Fetch the latest jobs

**Try asking me:**
• "Show me Python developer jobs"
• "Find remote data science positions"
• "What jobs are available in Berlin?"

Or use these commands:
/help - Show all commands
/jobs - Browse recent jobs
/remote - Remote positions only
/stats - Job statistics

What kind of job are you looking for?"""

    def _get_help_message(self) -> str:
        """Get the help message for /help command."""
        return """📖 **JobBot Commands**

**Search & Browse**
/jobs [query] - Search or browse jobs
/remote [query] - Remote positions only

**Information**
/stats - Job database statistics
/help - Show this message

**Management**
/scrape - Refresh job listings

**Natural Language**
You can also just ask me in plain English:
• "Show me frontend developer jobs"
• "What Python jobs are in Germany?"
• "Find me remote React positions"
• "How many jobs do you have?"

I'll do my best to help you find the perfect job! 🎯"""

    async def set_webhook(self, url: str) -> bool:
        """
        Set the Telegram webhook URL.

        Args:
            url: Full webhook URL (e.g., https://yourserver.com/api/v1/telegram/webhook)

        Returns:
            True if webhook was set successfully
        """
        if not self.bot:
            return False

        try:
            await self.bot.set_webhook(url=url)
            return True
        except Exception as e:
            print(f"Error setting webhook: {e}")
            return False

    async def delete_webhook(self) -> bool:
        """
        Delete the Telegram webhook (switch to polling mode).

        Returns:
            True if webhook was deleted successfully
        """
        if not self.bot:
            return False

        try:
            await self.bot.delete_webhook()
            return True
        except Exception as e:
            print(f"Error deleting webhook: {e}")
            return False

    async def get_webhook_info(self) -> dict:
        """
        Get current webhook information.

        Returns:
            Dict with webhook info or error
        """
        if not self.bot:
            return {"error": "Bot not configured"}

        try:
            info = await self.bot.get_webhook_info()
            return {
                "url": info.url,
                "has_custom_certificate": info.has_custom_certificate,
                "pending_update_count": info.pending_update_count,
                "last_error_date": str(info.last_error_date) if info.last_error_date else None,
                "last_error_message": info.last_error_message,
            }
        except Exception as e:
            return {"error": str(e)}
