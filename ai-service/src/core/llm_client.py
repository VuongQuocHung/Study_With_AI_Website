"""LLM API Client — Unified interface for Anthropic/OpenAI."""

import anthropic
from src.core.config import settings


def get_anthropic_client() -> anthropic.Anthropic:
    """Get Anthropic client instance."""
    return anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)


async def generate_text(
    prompt: str,
    system: str = "",
    model: str | None = None,
    max_tokens: int = 1024,
    temperature: float = 0.7,
) -> str:
    """Generate text using Anthropic Claude."""
    client = get_anthropic_client()
    model = model or settings.CONTENT_LLM_MODEL

    message = client.messages.create(
        model=model,
        max_tokens=max_tokens,
        temperature=temperature,
        system=system,
        messages=[{"role": "user", "content": prompt}],
    )

    return message.content[0].text


async def generate_text_streaming(
    prompt: str,
    system: str = "",
    model: str | None = None,
    max_tokens: int = 1024,
):
    """Stream text generation using Anthropic Claude."""
    client = get_anthropic_client()
    model = model or settings.CONTENT_LLM_MODEL

    with client.messages.stream(
        model=model,
        max_tokens=max_tokens,
        system=system,
        messages=[{"role": "user", "content": prompt}],
    ) as stream:
        for text in stream.text_stream:
            yield text
