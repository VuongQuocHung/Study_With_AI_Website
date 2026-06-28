from __future__ import annotations

from openai import OpenAI

from src.modules.content.core.config import get_settings
from src.modules.content.core.logger import get_logger

logger = get_logger(__name__)


class OpenAIEmbedder:
    """Singleton. Gọi OpenAI text-embedding-3 để chuyển text thành vector.

    Cách dùng:
        embedder = OpenAIEmbedder()  # Luôn trả về cùng một instance
        vector = embedder.embed_query("Cây nhị phân là gì?")
    """

    _instance: OpenAIEmbedder | None = None

    def __new__(cls) -> OpenAIEmbedder:
        """Tạo hoặc trả về instance duy nhất (Singleton pattern).

        Returns:
            Instance duy nhất của OpenAIEmbedder.
        """
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            settings = get_settings()

            cls._instance._client = OpenAI(api_key=settings.openai_api_key)
            cls._instance._model = settings.embedding_model
            cls._instance._dimension = settings.embedding_dimension
            cls._instance._batch_size = settings.embedding_batch_size

            logger.info(
                "OpenAIEmbedder initialized | model=%s | dim=%d | batch_size=%d",
                cls._instance._model,
                cls._instance._dimension,
                cls._instance._batch_size,
            )

        return cls._instance

    # ── Internal helper ──────────────────────────────────────────────────

    def _embed(self, texts: list[str]) -> list[list[float]]:
        """Gọi OpenAI API để embed một batch text.

        Args:
            texts: Danh sách text cần embed.

        Returns:
            Danh sách vector embedding.

        Raises:
            RuntimeError: Nếu API call thất bại.
        """
        try:
            response = self._client.embeddings.create(
                model=self._model,
                input=texts,
                dimensions=self._dimension,
            )
            return [item.embedding for item in response.data]

        except Exception as exc:
            logger.error("OpenAI embed failed | error=%s", exc)
            raise RuntimeError(f"OpenAI embedding API call failed: {exc}") from exc

    # ── Public API ───────────────────────────────────────────────────────

    def embed_document(self, text: str) -> list[float]:
        """Embed một chunk văn bản để lưu vào vector DB.

        Args:
            text: Nội dung chunk cần embed.

        Returns:
            Vector embedding dạng list float, kích thước = embedding_dimension.

        Raises:
            RuntimeError: Nếu API call thất bại.
        """
        return self._embed([text])[0]

    def embed_query(self, text: str) -> list[float]:
        """Embed câu hỏi của sinh viên để dùng cho retrieval.

        Args:
            text: Câu hỏi hoặc truy vấn của sinh viên.

        Returns:
            Vector embedding dạng list float, kích thước = embedding_dimension.

        Raises:
            RuntimeError: Nếu API call thất bại.
        """
        return self._embed([text])[0]

    def embed_batch(
        self, texts: list[str], task_type: str = "RETRIEVAL_DOCUMENT"
    ) -> list[list[float]]:
        """Embed nhiều văn bản trong một lần gọi API (hiệu quả hơn gọi từng cái).

        Tự động chia thành các batch nhỏ theo embedding_batch_size từ Settings
        để tránh vượt giới hạn API.

        Args:
            texts: Danh sách các văn bản cần embed.
            task_type: Không dùng tới với OpenAI (giữ lại để tương thích
                       interface với GeminiEmbedder cũ).

        Returns:
            Danh sách vector embedding, mỗi vector tương ứng với một text đầu vào.

        Raises:
            RuntimeError: Nếu API call thất bại.
        """
        if not texts:
            return []

        all_embeddings: list[list[float]] = []

        # Chia texts thành các batch nhỏ để tránh vượt limit API
        for i in range(0, len(texts), self._batch_size):
            batch = texts[i : i + self._batch_size]
            logger.debug(
                "Embedding batch %d/%d | size=%d",
                (i // self._batch_size) + 1,
                (len(texts) + self._batch_size - 1) // self._batch_size,
                len(batch),
            )
            batch_embeddings = self._embed(batch)
            all_embeddings.extend(batch_embeddings)

        logger.info("Batch embedding complete | total=%d", len(all_embeddings))
        return all_embeddings
