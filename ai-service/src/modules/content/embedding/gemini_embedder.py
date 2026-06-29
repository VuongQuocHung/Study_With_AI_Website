from __future__ import annotations

from google import genai
from google.genai import types

from src.modules.content.core.config import get_settings
from src.modules.content.core.logger import get_logger

logger = get_logger(__name__)


class GeminiEmbedder:
    """Singleton. Gọi Gemini text-embedding-004 để chuyển text thành vector.

    Lưu ý quan trọng về task_type:
        - "retrieval_document": dùng khi embed chunk lúc ingestion
        - "retrieval_query": dùng khi embed câu hỏi của sinh viên lúc query
        Truyền đúng task_type giúp chất lượng embedding tốt hơn đáng kể.

    Cách dùng:
        embedder = GeminiEmbedder()  # Luôn trả về cùng một instance
        vector = embedder.embed_query("Cây nhị phân là gì?")
    """

    _instance: GeminiEmbedder | None = None

    def __new__(cls) -> GeminiEmbedder:
        """Tạo hoặc trả về instance duy nhất (Singleton pattern).

        Returns:
            Instance duy nhất của GeminiEmbedder.
        """
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            settings = get_settings()

            # Khởi tạo Gemini client với API key
            cls._instance._client = genai.Client(api_key=settings.gemini_api_key)
            cls._instance._model = settings.embedding_model
            cls._instance._dimension = settings.embedding_dimension
            cls._instance._batch_size = settings.embedding_batch_size

            logger.info(
                "GeminiEmbedder initialized | model=%s | dim=%d | batch_size=%d",
                cls._instance._model,
                cls._instance._dimension,
                cls._instance._batch_size,
            )

        return cls._instance

    # ── Internal helper ──────────────────────────────────────────────────

    def _embed(self, texts: list[str], task_type: str) -> list[list[float]]:
        """Gọi Gemini API để embed một batch text.

        Args:
            texts: Danh sách text cần embed.
            task_type: "RETRIEVAL_DOCUMENT" hoặc "RETRIEVAL_QUERY".

        Returns:
            Danh sách vector embedding.

        Raises:
            RuntimeError: Nếu API call thất bại.
        """
        try:
            response = self._client.models.embed_content(
                model=self._model,
                contents=texts,
                config=types.EmbedContentConfig(
                    task_type=task_type,
                    output_dimensionality=self._dimension,
                ),
            )
            # response.embeddings là list[ContentEmbedding],
            # mỗi phần tử có thuộc tính .values chứa list[float]
            return [emb.values for emb in response.embeddings]

        except Exception as exc:
            logger.error("Gemini embed failed | task=%s | error=%s", task_type, exc)
            raise RuntimeError(f"Gemini embedding API call failed: {exc}") from exc

    # ── Public API ───────────────────────────────────────────────────────

    def embed_document(self, text: str) -> list[float]:
        """Embed một chunk văn bản để lưu vào vector DB.

        Sử dụng task_type="retrieval_document" để tối ưu embedding
        cho việc lưu trữ tài liệu.

        Args:
            text: Nội dung chunk cần embed.

        Returns:
            Vector embedding dạng list float, kích thước = embedding_dimension.

        Raises:
            RuntimeError: Nếu API call thất bại.
        """
        return self._embed([text], task_type="RETRIEVAL_DOCUMENT")[0]



    def embed_query(self, text: str) -> list[float]:
        """Embed câu hỏi của sinh viên để dùng cho retrieval.

        Sử dụng task_type="retrieval_query" để tối ưu embedding
        cho việc tìm kiếm.

        Args:
            text: Câu hỏi hoặc truy vấn của sinh viên.

        Returns:
            Vector embedding dạng list float, kích thước = embedding_dimension.

        Raises:
            RuntimeError: Nếu API call thất bại.
        """
        return self._embed([text], task_type="RETRIEVAL_QUERY")[0]



    def embed_batch(
        self, texts: list[str], task_type: str = "RETRIEVAL_DOCUMENT"
    ) -> list[list[float]]:
        """Embed nhiều văn bản trong một lần gọi API (hiệu quả hơn gọi từng cái).

        Tự động chia thành các batch nhỏ theo embedding_batch_size từ Settings
        để tránh vượt giới hạn API.

        Args:
            texts: Danh sách các văn bản cần embed.
            task_type: Loại task embedding, mặc định "RETRIEVAL_DOCUMENT".
                       Dùng "RETRIEVAL_QUERY" nếu embed nhiều câu hỏi cùng lúc.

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
            batch_embeddings = self._embed(batch, task_type=task_type)
            all_embeddings.extend(batch_embeddings)

        logger.info(
            "Batch embedding complete | total=%d | task=%s",
            len(all_embeddings),
            task_type,
        )
        return all_embeddings
