"""Ingestion Pipeline — điều phối toàn bộ luồng ingestion.

Luồng xử lý:
    File (PDF/DOCX/HTML/TXT/MD)
        → loader.load_document()       → LangChain Document (Markdown)
        → ParentChildChunker.chunk()   → list[(parent, [children])]
          (bao gồm LLM metadata sinh tự động cho mỗi chunk)
        → GeminiEmbedder.embed_batch() → list[vector]
        → QdrantDB.upsert()           → Lưu vào vector DB
"""

from __future__ import annotations

import logging
import time

from core.logger import get_logger
from embedding.gemini_embedder import GeminiEmbedder
from ingestion.chunker import ParentChildChunker
from ingestion.loader import load_document
from ingestion.metadata_generator import LLMMetadataGenerator
from models.schemas import Chunk
from vectordb.qdrant_client import QdrantDB

logger = get_logger(__name__)


class IngestionPipeline:
    """Điều phối toàn bộ luồng ingestion:
    Load → Chunk (+ LLM Metadata) → Embed → Lưu vào Qdrant.

    Pipeline này kết nối tất cả các component của tầng ingestion lại:
        - loader.load_document() để đọc file → Markdown Document
        - ParentChildChunker để chia nhỏ + sinh LLM metadata
        - GeminiEmbedder để embed chunks
        - QdrantDB để lưu trữ vector + payload

    Mặc định dùng ParentChildChunker vì chiến lược parent-child cho phép:
        - Retrieve bằng child chunk nhỏ (chính xác hơn)
        - Trả parent chunk lớn cho LLM (đủ ngữ cảnh hơn)

    Cách dùng:
        pipeline = IngestionPipeline()
        pipeline.run("lecture_notes.pdf")
        # Hoặc chạy nhiều file:
        pipeline.run_batch(["file1.pdf", "file2.docx", "notes.md"])

    Attributes:
        _chunker: ParentChildChunker instance.
        _embedder: GeminiEmbedder singleton.
        _vectordb: QdrantDB singleton.
    """

    def __init__(
        self,
        parent_chunk_size: int = 2000,
        child_chunk_size: int = 500,
        child_chunk_overlap: int = 100,
    ) -> None:
        """Khởi tạo IngestionPipeline.

        Tạo các component cần thiết: chunker (với LLM metadata generator
        tích hợp), embedder, và vector DB client.

        Args:
            parent_chunk_size: Kích thước tối đa cho parent chunk (số ký tự).
            child_chunk_size: Kích thước tối đa cho child chunk (số ký tự).
            child_chunk_overlap: Số ký tự overlap giữa child chunks liền kề.
        """
        # Metadata generator dùng chung cho chunker
        metadata_generator = LLMMetadataGenerator()

        self._chunker = ParentChildChunker(
            parent_chunk_size=parent_chunk_size,
            child_chunk_size=child_chunk_size,
            child_chunk_overlap=child_chunk_overlap,
            metadata_generator=metadata_generator,
        )
        self._embedder = GeminiEmbedder()
        self._vectordb = QdrantDB()

        logger.info(
            "IngestionPipeline initialized | parent=%d | child=%d | overlap=%d",
            parent_chunk_size, child_chunk_size, child_chunk_overlap,
        )

    def run(self, file_path: str) -> dict:
        """Chạy toàn bộ pipeline ingestion cho một file.

        Luồng xử lý:
            1. Load document từ file_path → Markdown Document
            2. Chia thành parent-child chunks (+ LLM sinh metadata)
            3. Embed tất cả child chunks (dùng để retrieval)
            4. Embed tất cả parent chunks (lưu kèm để trả context)
            5. Lưu chunks + embeddings vào Qdrant

        Args:
            file_path: Đường dẫn đến file cần ingest
                       (.pdf, .docx, .doc, .html, .txt, .md).

        Returns:
            Dict chứa thống kê:
                - file: tên file
                - parent_chunks: số parent chunks
                - child_chunks: số child chunks
                - status: "success" hoặc "failed"

        Raises:
            FileNotFoundError: Nếu file không tồn tại.
            ValueError: Nếu định dạng file không được hỗ trợ.
        """
        start_time = time.time()
        logger.info("Pipeline START | file=%s", file_path)

        # ── Bước 1: Load document ────────────────────────────────────────
        logger.info("Step 1/4: Loading document...")
        document = load_document(file_path)
        logger.info(
            "Document loaded | filename=%s | length=%d chars",
            document.metadata.get("filename"),
            len(document.page_content),
        )

        # ── Bước 2: Chunk + LLM metadata ────────────────────────────────
        logger.info("Step 2/4: Chunking + generating metadata...")
        parent_child_pairs = self._chunker.chunk(document)

        # Tách ra danh sách parent và child riêng
        parent_chunks: list[Chunk] = []
        child_chunks: list[Chunk] = []
        for parent, children in parent_child_pairs:
            parent_chunks.append(parent)
            child_chunks.extend(children)

        logger.info(
            "Chunking done | parents=%d | children=%d",
            len(parent_chunks), len(child_chunks),
        )

        # ── Bước 3: Embed ────────────────────────────────────────────────
        logger.info("Step 3/4: Embedding chunks...")

        # Embed child chunks (dùng cho retrieval)
        child_texts = [c.content for c in child_chunks]
        child_embeddings = self._embedder.embed_batch(
            child_texts, task_type="RETRIEVAL_DOCUMENT"
        )

        # Embed parent chunks (lưu kèm để trả context cho LLM)
        parent_texts = [p.content for p in parent_chunks]
        parent_embeddings = self._embedder.embed_batch(
            parent_texts, task_type="RETRIEVAL_DOCUMENT"
        )

        logger.info(
            "Embedding done | child_vectors=%d | parent_vectors=%d",
            len(child_embeddings), len(parent_embeddings),
        )

        # ── Bước 4: Lưu vào Qdrant ──────────────────────────────────────
        logger.info("Step 4/4: Upserting to Qdrant...")

        # Upsert child chunks (collection chính, dùng cho retrieval)
        self._vectordb.upsert(child_chunks, child_embeddings)

        # Upsert parent chunks (cùng collection, phân biệt bằng parent_id=None)
        self._vectordb.upsert(parent_chunks, parent_embeddings)

        elapsed = time.time() - start_time
        stats = {
            "file": document.metadata.get("filename", file_path),
            "parent_chunks": len(parent_chunks),
            "child_chunks": len(child_chunks),
            "status": "success",
        }

        logger.info(
            "Pipeline DONE | file=%s | parents=%d | children=%d | time=%.1fs",
            stats["file"], stats["parent_chunks"],
            stats["child_chunks"], elapsed,
        )

        return stats

    def run_batch(self, file_paths: list[str]) -> list[dict]:
        """Chạy ingestion tuần tự cho nhiều file.

        Gọi run() lần lượt cho mỗi file. Nếu một file lỗi,
        log lỗi và tiếp tục với file tiếp theo (không dừng toàn bộ batch).

        Args:
            file_paths: Danh sách đường dẫn đến các file cần ingest.

        Returns:
            Danh sách dict thống kê cho từng file (bao gồm cả file lỗi).
        """
        logger.info("Batch ingestion START | total_files=%d", len(file_paths))
        results: list[dict] = []

        for i, file_path in enumerate(file_paths, start=1):
            logger.info("── File %d/%d: %s ──", i, len(file_paths), file_path)

            try:
                stats = self.run(file_path)
                results.append(stats)
            except Exception as exc:
                logger.error(
                    "File FAILED | file=%s | error=%s", file_path, exc,
                )
                results.append({
                    "file": file_path,
                    "parent_chunks": 0,
                    "child_chunks": 0,
                    "status": f"failed: {exc}",
                })

        # Thống kê tổng
        success = sum(1 for r in results if r["status"] == "success")
        failed = len(results) - success

        logger.info(
            "Batch ingestion DONE | total=%d | success=%d | failed=%d",
            len(results), success, failed,
        )

        return results
