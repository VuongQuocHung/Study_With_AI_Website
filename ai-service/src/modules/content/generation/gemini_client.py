from __future__ import annotations

import time
from typing import Generator

from google import genai
from google.genai import types

from src.modules.content.core.config import get_settings
from src.modules.content.core.logger import get_logger

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# Retry defaults
# ---------------------------------------------------------------------------

_MAX_RETRIES = 3
_INITIAL_BACKOFF = 1.0  # seconds


class GeminiClient:
    """Singleton. Wrapper đơn giản cho Gemini 2.5 Flash API.

    Lấy GEMINI_API_KEY và GEMINI_MODEL từ Settings.
    Quản lý kết nối và cung cấp interface generate đơn giản.

    Cách dùng:
        client = GeminiClient()  # Luôn trả về cùng một instance
        response = client.generate("Giải thích cây nhị phân.")
    """

    _instance: GeminiClient | None = None

    def __new__(cls) -> GeminiClient:
        """Tạo hoặc trả về instance duy nhất (Singleton pattern).

        Lần đầu khởi tạo sẽ tạo kết nối đến Gemini API.

        Returns:
            Instance duy nhất của GeminiClient.
        """
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            settings = get_settings()

            cls._instance._client = genai.Client(
                api_key=settings.gemini_api_key,
            )
            cls._instance._model = settings.gemini_model

            logger.info(
                "GeminiClient initialized | model=%s", cls._instance._model
            )

        return cls._instance

    # ── Internal helper ───────────────────────────────────────────────────

    def _call_with_retry(
        self,
        prompt: str,
        temperature: float,
        max_output_tokens: int = 4096,
    ) -> str:
        """Gọi Gemini API với exponential backoff retry.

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
                response = self._client.models.generate_content(
                    model=self._model,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        temperature=temperature,
                        max_output_tokens=max_output_tokens,
                    ),
                )
                return response.text.strip()

            except Exception as exc:
                last_exc = exc
                logger.warning(
                    "Gemini API attempt %d/%d failed | error=%s",
                    attempt, _MAX_RETRIES, exc,
                )
                if attempt < _MAX_RETRIES:
                    time.sleep(backoff)
                    backoff *= 2  # exponential backoff

        raise RuntimeError(
            f"Gemini API call failed sau {_MAX_RETRIES} lần thử: {last_exc}"
        )

    # ── Public API ────────────────────────────────────────────────────────

    def generate(self, prompt: str, temperature: float = 0.7) -> str:
        """Gửi prompt lên Gemini và nhận về text response.

        Args:
            prompt: Nội dung prompt cần gửi.
            temperature: Độ ngẫu nhiên. Thấp hơn = chính xác hơn.
                         Dùng 0.3 khi sinh quiz/flashcard, 0.7 khi giải thích.

        Returns:
            Chuỗi text response từ Gemini.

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

    def generate_stream(self, prompt: str) -> Generator[str, None, None]:
        """Stream response từ Gemini từng token một (dùng cho chatbot UI).

        Args:
            prompt: Nội dung prompt cần gửi.

        Yields:
            Từng đoạn text nhỏ khi chúng được sinh ra bởi Gemini.

        Raises:
            RuntimeError: Nếu API call thất bại.
        """
        logger.debug("generate_stream | prompt_len=%d", len(prompt))

        try:
            response_stream = self._client.models.generate_content_stream(
                model=self._model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    temperature=0.7,
                    max_output_tokens=4096,
                ),
            )

            for chunk in response_stream:
                if chunk.text:
                    yield chunk.text

        except Exception as exc:
            logger.error("generate_stream failed | error=%s", exc)
            raise RuntimeError(
                f"Gemini streaming API call failed: {exc}"
            ) from exc

        logger.info("generate_stream complete | prompt_len=%d", len(prompt))
