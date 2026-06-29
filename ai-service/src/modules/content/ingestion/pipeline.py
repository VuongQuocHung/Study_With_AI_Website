"""Ingestion Pipeline — điều phối toàn bộ luồng ingestion.

Luồng xử lý:
    File (PDF/DOCX/HTML/TXT/MD)
        → loader.load_document()       → LangChain Document (Markdown)
        → ParentChildChunker.chunk()   → list[(parent, [children])]
          (bao gồm LLM metadata sinh tự động cho mỗi chunk)
        → OpenAIEmbedder.embed_batch() → list[vector]
        → QdrantDB.upsert()           → Lưu vào vector DB
        → BM25Index.build()+save()    → Lưu keyword index ra đĩa
"""

from __future__ import annotations

import asyncio
import logging
import time

from pathlib import Path

from src.modules.content.core.config import get_settings
from src.modules.content.core.logger import get_logger
from src.modules.content.embedding.openai_embedder import OpenAIEmbedder
from src.modules.content.indexing.bm25_index import BM25Index
from src.modules.content.ingestion.chunker import ParentChildChunker
from src.modules.content.ingestion.loader import SUPPORTED_EXTENSIONS, load_document
from src.modules.content.ingestion.metadata_generator import LLMMetadataGenerator
from src.modules.content.models.schemas import Chunk
from src.modules.content.vectordb.qdrant_client import QdrantDB

logger = get_logger(__name__)


class IngestionPipeline:
    """Điều phối toàn bộ luồng ingestion:
    Load → Chunk (+ LLM Metadata) → Embed → Lưu vào Qdrant.

    Pipeline này kết nối tất cả các component của tầng ingestion lại:
        - loader.load_document() để đọc file → Markdown Document
        - ParentChildChunker để chia nhỏ + sinh LLM metadata
        - OpenAIEmbedder để embed chunks
        - QdrantDB để lưu trữ vector + payload
        - BM25Index để lưu keyword index (phục vụ hybrid search)

    Mặc định dùng ParentChildChunker vì chiến lược parent-child cho phép:
        - Retrieve bằng child chunk nhỏ (chính xác hơn)
        - Trả parent chunk lớn cho LLM (đủ ngữ cảnh hơn)

    Cách dùng:
        pipeline = IngestionPipeline()
        pipeline.run("lecture_notes.pdf")
        # Hoặc chạy nhiều file:
        pipeline.run_batch(["file1.pdf", "file2.docx", "notes.md"])
        # Hoặc quét cả thư mục data (mỗi thư mục con = 1 môn học):
        pipeline.run_directory("data")

    Attributes:
        _chunker: ParentChildChunker instance.
        _embedder: OpenAIEmbedder singleton.
        _vectordb: QdrantDB singleton.
        _bm25_index: BM25Index — được rebuild và lưu lại sau mỗi file ingest.
        _bm25_path: Đường dẫn file lưu BM25 index (settings.bm25_store_path).
        _all_chunks: Toàn bộ chunk (parent + child) đã ingest, dùng để build
                     lại BM25Index (BM25Index.build() luôn build từ đầu,
                     không hỗ trợ add từng phần).
    """

    def __init__(
        self,
        parent_chunk_size: int = 2000,
        child_chunk_size: int = 500,
        child_chunk_overlap: int = 100,
    ) -> None:
        """Khởi tạo IngestionPipeline.

        Tạo các component cần thiết: chunker (với LLM metadata generator
        tích hợp), embedder, vector DB client, và BM25 index. Nếu đã có
        BM25 index lưu từ trước (settings.bm25_store_path), load lại để
        ingest thêm file mới không làm mất dữ liệu cũ.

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
        self._embedder = OpenAIEmbedder()
        self._vectordb = QdrantDB()

        self._bm25_index = BM25Index()
        self._bm25_path = get_settings().bm25_store_path
        self._all_chunks: list[Chunk] = []

        if Path(self._bm25_path).is_file():
            try:
                self._bm25_index.load(self._bm25_path)
                self._all_chunks = self._bm25_index.chunks
                logger.info(
                    "BM25 index loaded | path=%s | chunks=%d",
                    self._bm25_path, len(self._all_chunks),
                )
            except (FileNotFoundError, ValueError) as exc:
                logger.warning(
                    "BM25 index load failed, sẽ build mới | error=%s", exc,
                )

        logger.info(
            "IngestionPipeline initialized | parent=%d | child=%d | overlap=%d",
            parent_chunk_size, child_chunk_size, child_chunk_overlap,
        )

    def run(self, file_path: str, extra_metadata: dict | None = None) -> dict:
        """Chạy toàn bộ pipeline ingestion cho một file.

        Luồng xử lý:
            1. Load document từ file_path → Markdown Document
            2. Chia thành parent-child chunks (+ LLM sinh metadata)
            3. Embed tất cả child chunks (dùng để retrieval)
            4. Embed tất cả parent chunks (lưu kèm để trả context)
            5. Lưu chunks + embeddings vào Qdrant
            6. Rebuild + lưu BM25 index (cộng dồn với các file đã ingest
               trước đó trong cùng pipeline instance)

        Args:
            file_path: Đường dẫn đến file cần ingest
                       (.pdf, .docx, .doc, .html, .txt, .md).
            extra_metadata: Metadata bổ sung (VD: course_folder, source_file)
                             để merge vào document.metadata trước khi chunk.
                             Mọi key trong đây sẽ xuất hiện trong metadata
                             của từng chunk (parent + child).

        Returns:
            Dict chứa thống kê:
                - file: tên file
                - parent_chunks: số parent chunks
                - child_chunks: số child chunks
                - bm25_total_chunks: tổng số chunk hiện có trong BM25 index
                - status: "success" hoặc "failed"

        Raises:
            FileNotFoundError: Nếu file không tồn tại.
            ValueError: Nếu định dạng file không được hỗ trợ.
        """
        start_time = time.time()
        logger.info("Pipeline START | file=%s", file_path)

        # ── Bước 1: Load document ────────────────────────────────────────
        logger.info("Step 1/5: Loading document...")
        document = load_document(file_path)
        if extra_metadata:
            document.metadata.update(extra_metadata)
        logger.info(
            "Document loaded | filename=%s | length=%d chars",
            document.metadata.get("filename"),
            len(document.page_content),
        )

        # ── Bước 2: Chunk + LLM metadata ────────────────────────────────
        logger.info("Step 2/5: Chunking + generating metadata...")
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
        logger.info("Step 3/5: Embedding chunks...")

        # Embed child chunks (dùng cho retrieval)
        child_texts = [c.content for c in child_chunks]
        child_embeddings = asyncio.run(
            self._embedder.embed_batch_async(
                child_texts, task_type="RETRIEVAL_DOCUMENT"
            )
        )

        # Embed parent chunks (lưu kèm để trả context cho LLM)
        parent_texts = [p.content for p in parent_chunks]
        parent_embeddings = asyncio.run(
            self._embedder.embed_batch_async(
                parent_texts, task_type="RETRIEVAL_DOCUMENT"
            )
        )

        logger.info(
            "Embedding done | child_vectors=%d | parent_vectors=%d",
            len(child_embeddings), len(parent_embeddings),
        )

        # ── Bước 4: Lưu vào Qdrant ──────────────────────────────────────
        logger.info("Step 4/5: Upserting to Qdrant...")

        # Upsert child chunks (collection chính, dùng cho retrieval)
        self._vectordb.upsert(child_chunks, child_embeddings)

        # Upsert parent chunks (cùng collection, phân biệt bằng parent_id=None)
        self._vectordb.upsert(parent_chunks, parent_embeddings)

        # ── Bước 5: Rebuild + lưu BM25 index ────────────────────────────
        logger.info("Step 5/5: Updating BM25 index...")

        self._all_chunks.extend(parent_chunks)
        self._all_chunks.extend(child_chunks)
        self._bm25_index.build(self._all_chunks)
        self._bm25_index.save(self._bm25_path)

        elapsed = time.time() - start_time
        stats = {
            "file": document.metadata.get("filename", file_path),
            "parent_chunks": len(parent_chunks),
            "child_chunks": len(child_chunks),
            "bm25_total_chunks": len(self._all_chunks),
            "status": "success",
        }

        logger.info(
            "Pipeline DONE | file=%s | parents=%d | children=%d | "
            "bm25_total=%d | time=%.1fs",
            stats["file"], stats["parent_chunks"],
            stats["child_chunks"], stats["bm25_total_chunks"], elapsed,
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

    def run_directory(self, data_dir: str) -> list[dict]:
        """Quét toàn bộ thư mục data, ingest tất cả file theo từng môn học.

        Mỗi thư mục con cấp 1 nằm trong data_dir là một môn học (course),
        và chỉ chứa file (không có thư mục con). Hệ thống ingest từng file
        trong đó — giống run_batch() nhưng tự khám phá file thay vì phải
        truyền danh sách thủ công.

        Mỗi chunk (parent + child) được gắn thêm metadata:
            - course_folder: tên thư mục môn học (con cấp 1 của data_dir)
            - source_file: tên file gốc

        Args:
            data_dir: Đường dẫn đến thư mục data chứa các thư mục môn học.

        Returns:
            Danh sách dict thống kê cho từng file (bao gồm cả file lỗi),
            mỗi dict có thêm key "course_folder".

        Raises:
            FileNotFoundError: Nếu data_dir không tồn tại hoặc không phải
                                thư mục.
        """
        root = Path(data_dir)
        if not root.is_dir():
            raise FileNotFoundError(f"Thư mục không tồn tại: {data_dir}")

        course_dirs = sorted(p for p in root.iterdir() if p.is_dir())
        logger.info(
            "Directory ingestion START | data_dir=%s | courses=%d",
            data_dir, len(course_dirs),
        )

        results: list[dict] = []

        for course_dir in course_dirs:
            course_name = course_dir.name.strip()
            files = sorted(
                p for p in course_dir.iterdir()
                if p.is_file() and p.suffix.lower() in SUPPORTED_EXTENSIONS
            )

            logger.info(
                "── Course: %s | files=%d ──", course_name, len(files),
            )

            for file_path in files:
                try:
                    stats = self.run(
                        str(file_path),
                        extra_metadata={
                            "course_folder": course_name,
                            "source_file": file_path.name,
                        },
                    )
                    stats["course_folder"] = course_name
                    results.append(stats)
                except Exception as exc:
                    logger.error(
                        "File FAILED | course=%s | file=%s | error=%s",
                        course_name, file_path, exc,
                    )
                    results.append({
                        "file": str(file_path),
                        "course_folder": course_name,
                        "parent_chunks": 0,
                        "child_chunks": 0,
                        "status": f"failed: {exc}",
                    })

        success = sum(1 for r in results if r["status"] == "success")
        failed = len(results) - success

        logger.info(
            "Directory ingestion DONE | total=%d | success=%d | failed=%d",
            len(results), success, failed,
        )

        return results


def _main() -> None:
    """Chạy ingestion độc lập từ command line.

    Usage:
        # Ingest các file chỉ định
        python -m ingestion.pipeline file1.pdf file2.docx notes.md

        # Ingest toàn bộ thư mục data (mặc định, mỗi thư mục con = 1 môn học)
        python -m ingestion.pipeline
        python -m ingestion.pipeline --data-dir /path/khac
    """
    import argparse
    import json
    import sys

    _DEFAULT_DATA_DIR = (
        "/home/nguyen-thanh-dat/Documents/VinUni/C2-App-164/ai-service/data"
    )

    parser = argparse.ArgumentParser(
        description="Chạy IngestionPipeline cho file hoặc cả thư mục data.",
    )
    parser.add_argument(
        "files", nargs="*",
        help="Đường dẫn đến các file cần ingest (bỏ qua nếu muốn dùng --data-dir).",
    )
    parser.add_argument(
        "--data-dir",
        default=_DEFAULT_DATA_DIR,
        help=(
            "Đường dẫn đến thư mục data. Mỗi thư mục con cấp 1 được coi là "
            "một môn học, chỉ chứa file (không có thư mục con). Bỏ qua nếu "
            "có truyền files. "
            f"(default: {_DEFAULT_DATA_DIR})"
        ),
    )
    parser.add_argument(
        "--parent-chunk-size", type=int, default=2000,
    )
    parser.add_argument(
        "--child-chunk-size", type=int, default=500,
    )
    parser.add_argument(
        "--child-chunk-overlap", type=int, default=100,
    )
    args = parser.parse_args()

    pipeline = IngestionPipeline(
        parent_chunk_size=args.parent_chunk_size,
        child_chunk_size=args.child_chunk_size,
        child_chunk_overlap=args.child_chunk_overlap,
    )

    if args.files:
        if len(args.files) == 1:
            results = [pipeline.run(args.files[0])]
        else:
            results = pipeline.run_batch(args.files)
    else:
        results = pipeline.run_directory(args.data_dir)

    print(json.dumps(results, ensure_ascii=False, indent=2))

    if any(r["status"] != "success" for r in results):
        sys.exit(1)


if __name__ == "__main__":
    _main()
