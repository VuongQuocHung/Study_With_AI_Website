"""BM25 keyword index — tìm kiếm chunk bằng exact keyword matching.

Dùng thư viện ``rank-bm25``. Index được build trong RAM từ danh sách
Chunk đã ingest, hỗ trợ save/load để persist ra đĩa.

Tại sao cần BM25:
    Vector search giỏi semantic nhưng bỏ sót exact keyword
    (tên hàm, thuật ngữ kỹ thuật, tên thuật toán).
    BM25 bắt được những trường hợp đó.
    Kết hợp cả hai = Hybrid Search.
"""

from __future__ import annotations

import logging
import pickle
import re
from pathlib import Path

import numpy as np
from rank_bm25 import BM25Okapi

from src.modules.content.core.logger import get_logger
from src.modules.content.models.schemas import Chunk, SearchResult

logger = get_logger(__name__)


class _LegacyBM25Unpickler(pickle.Unpickler):
    """Load BM25 pickle files created before content imports were namespaced."""

    _MODULE_ALIASES = {
        "models.schemas": "src.modules.content.models.schemas",
    }

    def find_class(self, module: str, name: str):
        module = self._MODULE_ALIASES.get(module, module)
        return super().find_class(module, name)


class BM25Index:
    """Xây dựng và truy vấn BM25 keyword index trên toàn bộ chunks đã ingest.

    Dùng thư viện ``rank-bm25``. Index được build trong RAM khi khởi động
    bằng cách load tất cả chunks từ Qdrant rồi tokenize nội dung.

    Tại sao cần BM25: Vector search giỏi semantic nhưng bỏ sót exact keyword
    (tên hàm, thuật ngữ kỹ thuật). BM25 bắt được những trường hợp đó.
    Kết hợp cả hai = Hybrid Search.

    Attributes:
        _bm25: BM25Okapi instance (None nếu chưa build).
        _chunks: Danh sách chunk gốc (để map ngược từ index → Chunk).
        _is_built: Cờ kiểm tra index đã được build chưa.
    """

    def __init__(self) -> None:
        """Khởi tạo BM25Index rỗng.

        Cần gọi build() hoặc load() trước khi query().
        """
        self._bm25: BM25Okapi | None = None
        self._chunks: list[Chunk] = []
        self._is_built: bool = False

    def build(self, chunks: list[Chunk]) -> None:
        """Xây dựng BM25 index từ danh sách chunk.

        Tokenize nội dung mỗi chunk và tạo BM25 index trong bộ nhớ.
        Phải gọi hàm này trước khi dùng query().

        Args:
            chunks: Danh sách chunk cần index.

        Raises:
            ValueError: Nếu danh sách chunks rỗng.
        """
        if not chunks:
            raise ValueError("Danh sách chunks rỗng, không thể build BM25 index.")

        self._chunks = list(chunks)

        # Tokenize nội dung mỗi chunk
        tokenized_corpus = [self._tokenize(chunk.content) for chunk in self._chunks]

        # Xây dựng BM25 index
        self._bm25 = BM25Okapi(tokenized_corpus)
        self._is_built = True

        logger.info(
            "BM25 index built | total_chunks=%d | avg_tokens=%.0f",
            len(self._chunks),
            np.mean([len(tokens) for tokens in tokenized_corpus]),
        )

    def query(self, query_text: str, top_k: int) -> list[SearchResult]:
        """Tìm top_k chunk liên quan nhất theo BM25 score.

        Args:
            query_text: Câu truy vấn dạng text thô (không cần embed).
            top_k: Số lượng kết quả tối đa cần trả về.

        Returns:
            Danh sách SearchResult đã sắp xếp theo BM25 score giảm dần.

        Raises:
            RuntimeError: Nếu chưa gọi build() trước đó.
        """
        if not self._is_built or self._bm25 is None:
            raise RuntimeError(
                "BM25 index chưa được build. Gọi build() hoặc load() trước."
            )

        # Tokenize query
        tokenized_query = self._tokenize(query_text)

        # Tính BM25 score cho tất cả chunks
        scores = self._bm25.get_scores(tokenized_query)

        # Lấy top_k indices có score cao nhất
        top_k = min(top_k, len(self._chunks))
        top_indices = np.argsort(scores)[::-1][:top_k]

        results: list[SearchResult] = []
        for idx in top_indices:
            score = float(scores[idx])

            # Bỏ qua chunk có score = 0 (không match keyword nào)
            if score <= 0:
                continue

            chunk = self._chunks[idx]
            results.append(
                SearchResult(
                    id=chunk.id,
                    content=chunk.content,
                    section_title=chunk.section_title,
                    source = chunk.doc_id,
                    score=score,
                    metadata=chunk.metadata,
                )
            )

        logger.debug(
            "BM25 query | query='%s' | results=%d | top_score=%.3f",
            query_text[:50],
            len(results),
            results[0].score if results else 0.0,
        )

        return results

    def save(self, path: str) -> None:
        """Lưu index ra file để tái sử dụng, không cần build lại mỗi lần khởi động.

        Sử dụng pickle để serialize BM25 object và danh sách chunks.

        Args:
            path: Đường dẫn file để lưu index.

        Raises:
            RuntimeError: Nếu chưa gọi build() trước đó.
        """
        if not self._is_built or self._bm25 is None:
            raise RuntimeError(
                "BM25 index chưa được build. Gọi build() trước khi save()."
            )

        save_path = Path(path)
        save_path.parent.mkdir(parents=True, exist_ok=True)

        data = {
            "bm25": self._bm25,
            "chunks": self._chunks,
        }

        with open(save_path, "wb") as f:
            pickle.dump(data, f, protocol=pickle.HIGHEST_PROTOCOL)

        logger.info(
            "BM25 index saved | path=%s | chunks=%d",
            save_path, len(self._chunks),
        )

    def load(self, path: str) -> None:
        """Load index từ file đã lưu trước đó.

        Args:
            path: Đường dẫn file chứa index đã lưu.

        Raises:
            FileNotFoundError: Nếu file không tồn tại.
            ValueError: Nếu file không phải BM25 index hợp lệ.
        """
        load_path = Path(path)

        if not load_path.is_file():
            raise FileNotFoundError(f"BM25 index file không tồn tại: {path}")

        try:
            with open(load_path, "rb") as f:
                # data = pickle.load(f)
                data = _LegacyBM25Unpickler(f).load()  # noqa: S301

            if "bm25" not in data or "chunks" not in data:
                raise ValueError("File không chứa BM25 index hợp lệ.")

            self._bm25 = data["bm25"]
            self._chunks = data["chunks"]
            self._is_built = True

            logger.info(
                "BM25 index loaded | path=%s | chunks=%d",
                load_path, len(self._chunks),
            )

        except (
            pickle.UnpicklingError,
            KeyError,
            EOFError,
            ModuleNotFoundError,
            AttributeError,
        ) as exc:
            raise ValueError(
                f"File không phải BM25 index hợp lệ: {exc}"
            ) from exc

    @staticmethod
    def _tokenize(text: str) -> list[str]:
        """Tokenize text đơn giản cho BM25.

        Chuyển lowercase, loại bỏ ký tự đặc biệt, tách theo khoảng trắng.
        Giữ lại các token có ý nghĩa (>= 1 ký tự).

        Args:
            text: Chuỗi text cần tokenize.

        Returns:
            Danh sách token đã chuẩn hóa.
        """
        # Lowercase
        text = text.lower()

        # Giữ chữ cái (Unicode — hỗ trợ tiếng Việt), số, và khoảng trắng
        text = re.sub(r"[^\w\s]", " ", text)

        # Tách theo khoảng trắng, loại bỏ token rỗng
        tokens = text.split()

        return tokens

    @property
    def is_built(self) -> bool:
        """Kiểm tra index đã được build chưa."""
        return self._is_built

    @property
    def size(self) -> int:
        """Số lượng chunk trong index."""
        return len(self._chunks)

    @property
    def chunks(self) -> list[Chunk]:
        """Danh sách chunk hiện có trong index (rỗng nếu chưa build/load)."""
        return list(self._chunks)
