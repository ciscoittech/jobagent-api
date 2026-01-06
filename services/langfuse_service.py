from langfuse.callback import CallbackHandler
from langfuse import Langfuse
from config import get_settings

# Initialize Langfuse client for evaluations
_langfuse_client = None


def get_langfuse_client() -> Langfuse | None:
    """Get Langfuse client for evaluations and scoring"""
    global _langfuse_client

    if _langfuse_client is not None:
        return _langfuse_client

    settings = get_settings()

    if not settings.langfuse_secret_key or not settings.langfuse_public_key:
        print("Langfuse not configured, skipping")
        return None

    _langfuse_client = Langfuse(
        secret_key=settings.langfuse_secret_key,
        public_key=settings.langfuse_public_key,
        host=settings.langfuse_url,
    )
    return _langfuse_client


def get_langfuse_handler(
    user_id: str | None = None,
    session_id: str | None = None,
    trace_name: str = "chat",
    metadata: dict | None = None,
) -> CallbackHandler | None:
    """Get Langfuse callback handler for LangChain tracing"""
    settings = get_settings()

    if not settings.langfuse_secret_key or not settings.langfuse_public_key:
        print("Langfuse not configured, skipping tracing")
        return None

    return CallbackHandler(
        secret_key=settings.langfuse_secret_key,
        public_key=settings.langfuse_public_key,
        host=settings.langfuse_url,
        user_id=user_id,
        session_id=session_id,
        trace_name=trace_name,
        metadata=metadata or {},
    )


def score_trace(trace_id: str, name: str, value: float, comment: str | None = None):
    """Add a score to a Langfuse trace for evaluation"""
    client = get_langfuse_client()
    if not client:
        return

    client.score(
        trace_id=trace_id,
        name=name,
        value=value,
        comment=comment,
    )


def log_evaluation(
    trace_id: str,
    scores: dict[str, float],
    feedback: str | None = None,
):
    """Log multiple evaluation scores for a trace"""
    client = get_langfuse_client()
    if not client:
        return

    for name, value in scores.items():
        client.score(
            trace_id=trace_id,
            name=name,
            value=value,
            comment=feedback,
        )
