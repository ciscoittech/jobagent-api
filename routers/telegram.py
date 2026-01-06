"""
Telegram Webhook Router
=======================
API endpoints for Telegram bot webhook and management.

This router handles:
- POST /api/v1/telegram/webhook - Receive Telegram updates
- POST /api/v1/telegram/set-webhook - Configure webhook URL
- DELETE /api/v1/telegram/webhook - Remove webhook
- GET /api/v1/telegram/webhook-info - Get webhook status

Webhook Flow:
1. Telegram sends update to POST /webhook
2. Router passes to TelegramService
3. Service processes with JobAgent
4. Response sent back to user via Bot API

Security Note:
- The webhook endpoint receives raw updates from Telegram
- In production, verify the request comes from Telegram
- Consider adding a secret token to the webhook URL

Usage:
    # Set webhook (call once on deploy)
    curl -X POST "http://localhost:8001/api/v1/telegram/set-webhook?url=https://yourserver.com/api/v1/telegram/webhook"

    # Check webhook status
    curl http://localhost:8001/api/v1/telegram/webhook-info
"""

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel

from db.connection import get_db
from config import get_settings
from services.telegram_service import TelegramService


router = APIRouter()


class WebhookResponse(BaseModel):
    """Response model for webhook operations."""
    success: bool
    message: str


class WebhookInfo(BaseModel):
    """Response model for webhook info."""
    url: str | None
    has_custom_certificate: bool | None
    pending_update_count: int | None
    last_error_date: str | None
    last_error_message: str | None
    error: str | None = None


@router.post("/telegram/webhook")
async def telegram_webhook(
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """
    Receive Telegram webhook updates.

    This endpoint is called by Telegram when a user sends a message
    to the bot. It processes the update and sends a response.

    The endpoint returns 200 OK quickly to acknowledge receipt,
    while processing happens async.

    Security:
    - In production, add a secret token to the URL
    - Verify X-Telegram-Bot-Api-Secret-Token header
    """
    settings = get_settings()

    if not settings.telegram_enabled:
        return {"status": "bot not configured"}

    try:
        # Parse the update from request body
        update_data = await request.json()

        # Process the update
        service = TelegramService(db)
        await service.handle_update(update_data)

        return {"status": "ok"}

    except Exception as e:
        # Log error but return 200 to prevent Telegram retries
        print(f"Telegram webhook error: {e}")
        return {"status": "error", "message": str(e)}


@router.post("/telegram/set-webhook", response_model=WebhookResponse)
async def set_telegram_webhook(
    url: str = Query(..., description="Full webhook URL"),
    db: AsyncSession = Depends(get_db),
):
    """
    Set the Telegram webhook URL.

    Call this once when deploying to register your webhook URL
    with Telegram. The URL must be HTTPS in production.

    Query Parameters:
    - url: Full webhook URL (e.g., https://yourserver.com/api/v1/telegram/webhook)

    Example:
        POST /api/v1/telegram/set-webhook?url=https://example.com/api/v1/telegram/webhook
    """
    settings = get_settings()

    if not settings.telegram_enabled:
        return WebhookResponse(
            success=False,
            message="Telegram bot not configured. Set TELEGRAM_BOT_TOKEN in .env"
        )

    service = TelegramService(db)
    success = await service.set_webhook(url)

    if success:
        return WebhookResponse(
            success=True,
            message=f"Webhook set to: {url}"
        )
    else:
        return WebhookResponse(
            success=False,
            message="Failed to set webhook. Check bot token and URL."
        )


@router.delete("/telegram/webhook", response_model=WebhookResponse)
async def delete_telegram_webhook(
    db: AsyncSession = Depends(get_db),
):
    """
    Delete the Telegram webhook.

    This switches the bot to polling mode. Useful for local development
    or when you need to use getUpdates instead of webhooks.
    """
    settings = get_settings()

    if not settings.telegram_enabled:
        return WebhookResponse(
            success=False,
            message="Telegram bot not configured"
        )

    service = TelegramService(db)
    success = await service.delete_webhook()

    if success:
        return WebhookResponse(
            success=True,
            message="Webhook deleted. Bot is now in polling mode."
        )
    else:
        return WebhookResponse(
            success=False,
            message="Failed to delete webhook"
        )


@router.get("/telegram/webhook-info", response_model=WebhookInfo)
async def get_telegram_webhook_info(
    db: AsyncSession = Depends(get_db),
):
    """
    Get current Telegram webhook information.

    Returns the current webhook URL, pending updates count,
    and any error messages from the last webhook attempt.

    Useful for debugging webhook issues.
    """
    settings = get_settings()

    if not settings.telegram_enabled:
        return WebhookInfo(
            url=None,
            has_custom_certificate=None,
            pending_update_count=None,
            last_error_date=None,
            last_error_message=None,
            error="Telegram bot not configured"
        )

    service = TelegramService(db)
    info = await service.get_webhook_info()

    if "error" in info:
        return WebhookInfo(
            url=None,
            has_custom_certificate=None,
            pending_update_count=None,
            last_error_date=None,
            last_error_message=None,
            error=info["error"]
        )

    return WebhookInfo(**info)


@router.get("/telegram/status")
async def get_telegram_status():
    """
    Get Telegram bot configuration status.

    Quick check to see if the bot is configured.
    """
    settings = get_settings()

    return {
        "enabled": settings.telegram_enabled,
        "webhook_url_configured": bool(settings.telegram_webhook_url),
        "message": "Bot is configured" if settings.telegram_enabled else "Set TELEGRAM_BOT_TOKEN to enable"
    }
