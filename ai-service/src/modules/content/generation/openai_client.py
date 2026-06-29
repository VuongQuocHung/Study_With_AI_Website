from __future__ import annotations

import asyncio
import time
from collections.abc import AsyncGenerator

from openai import AsyncOpenAI, OpenAI

from src.modules.content.core.config import get_settings
from src.modules.content.core.logger import get_logger

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# Retry defaults
# ---------------------------------------------------------------------------

_MAX_RETRIES = 3
_INITIAL_BACKOFF = 1.0  # seconds


class OpenAIClient:
    """Singleton. Wrapper đơn giản cho OpenAI Chat Completions API.

    Lấy OPENAI_API_KEY và OPENAI_MODEL từ Settings.
    Quản lý kết nối và cung cấp interface generate đơn giản.

    Cách dùng:
        client = OpenAIClient()  # Luôn trả về cùng một instance
        response = client.generate("Giải thích cây nhị phân.")
    """

    _instance: OpenAIClient | None = None

    def __new__(cls) -> OpenAIClient:
        """Tạo hoặc trả về instance duy nhất (Singleton pattern).

        Lần đầu khởi tạo sẽ tạo kết nối đến OpenAI API.

        Returns:
            Instance duy nhất của OpenAIClient.
        """
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            settings = get_settings()

            cls._instance._client = OpenAI(api_key=settings.openai_api_key)
            cls._instance._openai_api_key = settings.openai_api_key
            cls._instance._async_client = None
            cls._instance._async_loop_id = None
            cls._instance._model = settings.openai_model

            logger.info(
                "OpenAIClient initialized | model=%s", cls._instance._model
            )

        return cls._instance

    # ── Internal helper ───────────────────────────────────────────────────

    def _get_async_client(self) -> AsyncOpenAI:
        loop_id = id(asyncio.get_running_loop())
        if self._async_client is None or self._async_loop_id != loop_id:
            self._async_client = AsyncOpenAI(api_key=self._openai_api_key)
            self._async_loop_id = loop_id
        return self._async_client

    def _call_with_retry(
        self,
        prompt: str,
        temperature: float,
        max_output_tokens: int = 4096,
    ) -> str:
        """Gọi OpenAI API với exponential backoff retry.

        Args:
            prompt: Nội dung prompt cần gửi.
            temperature: Độ ngẫu nhiên cho response.
            max_output_tokens: Giới hạn token output.

        Returns:
            Chuỗi text response đã strip.

        Raises:
            RuntimeError: Nếu API call thất bại sau số lần retry tối đa.
        """
        last_exc: Exception | None = None
        backoff = _INITIAL_BACKOFF

        for attempt in range(1, _MAX_RETRIES + 1):
            try:
                response = self._client.chat.completions.create(
                    model=self._model,
                    messages=[{"role": "user", "content": prompt}],
                    temperature=temperature,
                    max_tokens=max_output_tokens,
                )
                return response.choices[0].message.content.strip()

            except Exception as exc:
                last_exc = exc
                logger.warning(
                    "OpenAI API attempt %d/%d failed | error=%s",
                    attempt, _MAX_RETRIES, exc,
                )
                if attempt < _MAX_RETRIES:
                    time.sleep(backoff)
                    backoff *= 2  # exponential backoff

        raise RuntimeError(
            f"OpenAI API call failed sau {_MAX_RETRIES} lần thử: {last_exc}"
        )

    # ── Public API ────────────────────────────────────────────────────────

    def generate(self, prompt: str, temperature: float = 0.7) -> str:
        """Gửi prompt lên OpenAI và nhận về text response.

        Args:
            prompt: Nội dung prompt cần gửi.
            temperature: Độ ngẫu nhiên. Thấp hơn = chính xác hơn.
                         Dùng 0.3 khi sinh quiz/flashcard, 0.7 khi giải thích.

        Returns:
            Chuỗi text response từ OpenAI.

        Raises:
            RuntimeError: Nếu API call thất bại sau số lần retry tối đa.
        """
        logger.debug(
            "generate | temp=%.1f | prompt_len=%d", temperature, len(prompt)
        )

        result = self._call_with_retry(
            prompt=prompt,
            temperature=temperature,
        )

        logger.info(
            "generate complete | response_len=%d | prompt_len=%d",
            len(result), len(prompt),
        )
        return result

    async def generate_stream(self, prompt: str) -> AsyncGenerator[str, None]:
        """Stream response từ OpenAI từng token một (dùng cho chatbot UI).

        Args:
            prompt: Nội dung prompt cần gửi.

        Yields:
            Từng đoạn text nhỏ khi chúng được sinh ra bởi OpenAI.

        Raises:
            RuntimeError: Nếu API call thất bại.
        """
        logger.debug("generate_stream | prompt_len=%d", len(prompt))

        try:
            response_stream = await self._get_async_client().chat.completions.create(
                model=self._model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.7,
                max_tokens=4096,
                stream=True,
            )

            async for chunk in response_stream:
                if not chunk.choices:
                    continue
                delta = chunk.choices[0].delta.content
                if delta:
                    yield delta

        except Exception as exc:
            logger.error("generate_stream failed | error=%s", exc)
            raise RuntimeError(
                f"OpenAI streaming API call failed: {exc}"
            ) from exc

        logger.info("generate_stream complete | prompt_len=%d", len(prompt))
