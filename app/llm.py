"""Thin wrapper around the Anthropic API. Everything works without a key (LLM features degrade gracefully)."""
from __future__ import annotations

from functools import lru_cache

from .config import settings


@lru_cache(maxsize=1)
def get_client():
    if not settings.anthropic_api_key:
        return None
    try:
        import anthropic
    except ImportError:
        return None
    return anthropic.Anthropic(api_key=settings.anthropic_api_key)


def available() -> bool:
    return get_client() is not None


def complete(system: str, content, max_tokens: int = 1200) -> str:
    client = get_client()
    if client is None:
        raise RuntimeError("ANTHROPIC_API_KEY is not set")
    msg = client.messages.create(model=settings.model, max_tokens=max_tokens, system=system,
                                 messages=[{"role": "user", "content": content}])
    return "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")
