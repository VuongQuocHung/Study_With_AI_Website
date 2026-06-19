"""LLM API Client — Unified interface for OpenAI."""

from openai import AsyncOpenAI
from src.core.config import settings


def get_openai_client() -> AsyncOpenAI:
    """Get OpenAI client instance."""
    return AsyncOpenAI(api_key=settings.OPENAI_API_KEY)


async def generate_text(
    prompt: str,
    system: str = "",
    model: str | None = None,
    max_tokens: int = 1024,
    temperature: float = 0.7,
) -> str:
    """Generate text using OpenAI."""
    client = get_openai_client()
    model = model or settings.CONTENT_LLM_MODEL

    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})

    response = await client.chat.completions.create(
        model=model,
        max_tokens=max_tokens,
        temperature=temperature,
        messages=messages,
    )

    return response.choices[0].message.content


async def generate_text_streaming(
    prompt: str,
    system: str = "",
    model: str | None = None,
    max_tokens: int = 1024,
):
    """Stream text generation using OpenAI."""
    client = get_openai_client()
    model = model or settings.CONTENT_LLM_MODEL

    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})

    stream = await client.chat.completions.create(
        model=model,
        max_tokens=max_tokens,
        messages=messages,
        stream=True,
    )

    async for chunk in stream:
        delta = chunk.choices[0].delta.content
        if delta:
            yield delta
