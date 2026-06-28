"""Abstract base class cho tất cả vector database implementations.

Nếu muốn thêm DB mới (Qdrant, Weaviate, Chroma, Pinecone...),
chỉ cần kế thừa AbstractVectorDB và implement các method abstract.
Không cần thay đổi code ở bất kỳ chỗ nào khác (Strategy Pattern).

Hiện tại project sử dụng QdrantDB (xem qdrant_client.py).
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from src.modules.content.models.schemas import Chunk, SearchResult


class AbstractVectorDB(ABC):
    """Interface chuẩn cho tất cả vector database.

    Nếu muốn thêm DB mới (Weaviate, Chroma...),
    chỉ cần kế thừa class này và implement các method abstract.
    Không cần thay đổi code ở bất kỳ chỗ nào khác.

    Cách dùng:
        db: AbstractVectorDB = QdrantDB()
        db.upsert(chunks, embeddings)
        results = db.query(query_vector, top_k=5)
    """

    @abstractmethod
    def upsert(self, chunks: list[Chunk], embeddings: list[list[float]]) -> None:
        """Chèn hoặc cập nhật chunks và vector tương ứng vào DB.

        Nếu chunk với cùng ID đã tồn tại, cập nhật nội dung và vector.
        Nếu chưa tồn tại, chèn mới.

        Args:
            chunks: Danh sách chunk cần lưu.
            embeddings: Danh sách vector embedding tương ứng, cùng thứ tự với chunks.

        Raises:
            ValueError: Nếu số lượng chunks và embeddings không khớp nhau.
            ConnectionError: Nếu không kết nối được đến DB.
        """

    @abstractmethod
    def query(
        self,
        query_vector: list[float],
        top_k: int,
        filters: dict | None = None,
    ) -> list[SearchResult]:
        """Tìm top_k chunk gần nhất với query_vector.

        Args:
            query_vector: Vector embedding của câu truy vấn.
            top_k: Số lượng kết quả tối đa cần trả về.
            filters: Dict lọc theo metadata,
                     VD: {"subject": "Cấu trúc dữ liệu và giải thuật",
                          "difficulty_level": "medium"}.
                     None nếu không cần lọc.

        Returns:
            Danh sách SearchResult đã sắp xếp theo score giảm dần.

        Raises:
            ConnectionError: Nếu không kết nối được đến DB.
        """

    @abstractmethod
    def delete(self, chunk_ids: list[str]) -> None:
        """Xoá các chunks theo danh sách ID.

        Args:
            chunk_ids: Danh sách ID của chunks cần xoá.

        Raises:
            ConnectionError: Nếu không kết nối được đến DB.
        """

    @abstractmethod
    def count(self) -> int:
        """Đếm tổng số vector (point) trong collection.

        Returns:
            Số lượng vector hiện có trong DB.

        Raises:
            ConnectionError: Nếu không kết nối được đến DB.
        """

    @abstractmethod
    def health_check(self) -> bool:
        """Kiểm tra kết nối đến DB còn hoạt động không.

        Returns:
            True nếu kết nối bình thường, False nếu có lỗi.
        """
