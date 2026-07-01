"""Markdown chunker — chia Document (Markdown) thành các Chunk.

Vì tất cả file đã được loader chuyển về Markdown, chunker chỉ cần
xử lý duy nhất Markdown format.

Chiến lược chunking:
    1. MarkdownSectionChunker: Tách theo heading (#, ##, ###), mỗi section
       trở thành một Chunk. Section quá dài sẽ được chia nhỏ thêm bằng
       RecursiveCharacterTextSplitter.
    2. ParentChildChunker: Mỗi section (parent) chứa nhiều chunk con (children).
       Retrieve child chunk nhỏ → trả parent chunk lớn cho LLM có đủ ngữ cảnh.

Metadata mỗi chunk bao gồm:
    - section_title: tiêu đề heading
    - doc_id: tên file gốc
    - toàn bộ document.metadata (filename, filepath, file_type, và các field
      tự thêm như course_folder, source_file khi ingest theo thư mục)
    - subject, topics, difficulty_level, bloom_level, has_code: sinh bởi LLM
"""

from __future__ import annotations

import logging
import uuid

from langchain_core.documents import Document
from langchain_text_splitters import (
    MarkdownHeaderTextSplitter,
    RecursiveCharacterTextSplitter,
)

from src.modules.content.ingestion.metadata_generator import LLMMetadataGenerator
from src.modules.content.models.schemas import Chunk

logger = logging.getLogger(__name__)

# Các cấp heading Markdown dùng để tách section
_MARKDOWN_HEADERS = [
    ("#", "h1"),
    ("##", "h2"),
    ("###", "h3"),
]


def _enrich_metadata(chunk: Chunk, generator: LLMMetadataGenerator) -> None:
    """Gọi LLM sinh metadata và merge vào chunk.metadata.

    Nếu LLM call lỗi, giữ nguyên metadata cơ bản (section_title)
    và log warning thay vì raise exception.

    Args:
        chunk: Chunk cần bổ sung metadata.
        generator: LLMMetadataGenerator instance.
    """
    try:
        llm_meta = generator.generate(chunk)
        chunk.metadata.update(llm_meta.model_dump())
    except (RuntimeError, ValueError) as exc:
        logger.warning(
            "LLM metadata failed, skipping | chunk_id=%s | error=%s",
            chunk.id, exc,
        )


class MarkdownSectionChunker:
    """Chia Markdown Document thành các Chunk dựa theo heading.

    Luồng xử lý:
        1. Dùng MarkdownHeaderTextSplitter tách theo #, ##, ### → mỗi section
           trở thành một đoạn riêng biệt kèm tiêu đề.
        2. Nếu section nào dài hơn chunk_size, tiếp tục chia nhỏ bằng
           RecursiveCharacterTextSplitter (giữ overlap giữa các chunk).
        3. Mỗi đoạn cuối cùng được gói thành Chunk dataclass.
        4. Gọi LLMMetadataGenerator sinh metadata (subject, topics, ...) và
           merge vào chunk.metadata.

    Attributes:
        chunk_size: Kích thước tối đa của mỗi chunk (số ký tự).
        chunk_overlap: Số ký tự overlap giữa các chunk liền kề.
        _metadata_generator: LLMMetadataGenerator để sinh metadata tự động.
    """

    def __init__(
        self,
        chunk_size: int = 1000,
        chunk_overlap: int = 200,
        metadata_generator: LLMMetadataGenerator | None = None,
    ) -> None:
        """Khởi tạo MarkdownSectionChunker.

        Args:
            chunk_size: Kích thước tối đa của mỗi chunk (số ký tự).
            chunk_overlap: Số ký tự overlap giữa các chunk liền kề.
            metadata_generator: LLMMetadataGenerator instance. Nếu None,
                sẽ tự tạo mới.

        Raises:
            ValueError: Nếu chunk_size <= 0 hoặc chunk_overlap < 0
                         hoặc chunk_overlap >= chunk_size.
        """
        if chunk_size <= 0:
            raise ValueError(f"chunk_size phải > 0, nhận được {chunk_size}")
        if chunk_overlap < 0:
            raise ValueError(f"chunk_overlap phải >= 0, nhận được {chunk_overlap}")
        if chunk_overlap >= chunk_size:
            raise ValueError(
                f"chunk_overlap ({chunk_overlap}) phải < chunk_size ({chunk_size})"
            )

        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self._metadata_generator = metadata_generator or LLMMetadataGenerator()

        # Splitter tách theo heading Markdown
        self._header_splitter = MarkdownHeaderTextSplitter(
            headers_to_split_on=_MARKDOWN_HEADERS,
            strip_headers=False,
        )

        # Splitter chia nhỏ section quá dài
        self._text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            separators=["\n\n", "\n", ". ", " ", ""],
        )

    def chunk(self, document: Document) -> list[Chunk]:
        """Chia một Markdown Document thành danh sách các Chunk.

        Mỗi chunk được gắn:
            - section_title: tiêu đề heading chứa chunk
            - doc_id: lấy từ metadata["filename"] của Document gốc
            - metadata: bao gồm section_title + LLM-generated metadata
              (subject, topics, difficulty_level, bloom_level, has_code)
            - parent_id: None (không dùng parent-child ở đây)
            - id: UUID duy nhất

        Args:
            document: LangChain Document với page_content là Markdown.

        Returns:
            Danh sách các Chunk đã được tách từ document.
        """
        doc_id = document.metadata.get("filename", "unknown")

        # Bước 1: Tách theo heading → list[Document]
        header_splits = self._header_splitter.split_text(document.page_content)

        chunks: list[Chunk] = []

        for section_doc in header_splits:
            # Xây section_title từ metadata heading
            section_title = self._build_section_title(section_doc.metadata)

            # Bước 2: Nếu section quá dài → chia nhỏ tiếp
            if len(section_doc.page_content) > self.chunk_size:
                sub_splits = self._text_splitter.split_text(section_doc.page_content)
                for sub_text in sub_splits:
                    chunks.append(
                        Chunk(
                            id=str(uuid.uuid4()),
                            content=sub_text,
                            section_title=section_title,
                            parent_id=None,
                            doc_id=doc_id,
                            metadata={**document.metadata, "section_title": section_title},
                        )
                    )
            else:
                chunks.append(
                    Chunk(
                        id=str(uuid.uuid4()),
                        content=section_doc.page_content,
                        section_title=section_title,
                        parent_id=None,
                        doc_id=doc_id,
                        metadata={**document.metadata, "section_title": section_title},
                    )
                )

        # Bước 3: Sinh metadata LLM cho từng chunk và merge vào metadata
        logger.info("Generating LLM metadata for %d chunks...", len(chunks))
        for chunk_obj in chunks:
            _enrich_metadata(chunk_obj, self._metadata_generator)

        return chunks

    @staticmethod
    def _build_section_title(header_metadata: dict) -> str:
        """Xây dựng section_title từ metadata heading của MarkdownHeaderTextSplitter.

        VD: {"h1": "Chapter 1", "h2": "Binary Tree"} → "Chapter 1 > Binary Tree"

        Args:
            header_metadata: Dict chứa các cấp heading (h1, h2, h3).

        Returns:
            Chuỗi section title, phân cách bởi " > ".
        """
        parts: list[str] = []
        for level in ("h1", "h2", "h3"):
            if level in header_metadata:
                parts.append(header_metadata[level])
        return " > ".join(parts) if parts else ""


class ParentChildChunker:
    """Tạo cặp (parent_chunk, [child_chunks]) từ Markdown Document.

    Chiến lược:
        1. Tách document theo heading → mỗi section = 1 parent chunk
        2. Trong mỗi section, chia nhỏ tiếp → child chunks
        3. Retrieve bằng child chunk nhỏ (chính xác hơn)
        4. Trả parent chunk lớn cho LLM (đủ ngữ cảnh hơn)
        5. Gọi LLM sinh metadata cho mỗi chunk (parent + children)

    Attributes:
        parent_chunk_size: Kích thước tối đa của parent chunk.
        child_chunk_size: Kích thước tối đa của child chunk.
        child_chunk_overlap: Số ký tự overlap giữa các child chunk.
        _metadata_generator: LLMMetadataGenerator để sinh metadata tự động.
    """

    def __init__(
        self,
        parent_chunk_size: int = 2000,
        child_chunk_size: int = 500,
        child_chunk_overlap: int = 100,
        metadata_generator: LLMMetadataGenerator | None = None,
    ) -> None:
        """Khởi tạo ParentChildChunker.

        Args:
            parent_chunk_size: Kích thước tối đa cho parent chunk (số ký tự).
            child_chunk_size: Kích thước tối đa cho mỗi child chunk (số ký tự).
            child_chunk_overlap: Số ký tự overlap giữa child chunks liền kề.
            metadata_generator: LLMMetadataGenerator instance. Nếu None,
                sẽ tự tạo mới.

        Raises:
            ValueError: Nếu child_chunk_size <= 0 hoặc
                         child_chunk_size >= parent_chunk_size.
        """
        if child_chunk_size <= 0:
            raise ValueError(
                f"child_chunk_size phải > 0, nhận được {child_chunk_size}"
            )
        if child_chunk_size >= parent_chunk_size:
            raise ValueError(
                f"child_chunk_size ({child_chunk_size}) phải < "
                f"parent_chunk_size ({parent_chunk_size})"
            )

        self.parent_chunk_size = parent_chunk_size
        self.child_chunk_size = child_chunk_size
        self.child_chunk_overlap = child_chunk_overlap
        self._metadata_generator = metadata_generator or LLMMetadataGenerator()

        # Tách section theo heading → parent chunks
        self._header_splitter = MarkdownHeaderTextSplitter(
            headers_to_split_on=_MARKDOWN_HEADERS,
            strip_headers=False,
        )

        # Chia nhỏ parent quá dài
        self._parent_splitter = RecursiveCharacterTextSplitter(
            chunk_size=parent_chunk_size,
            chunk_overlap=0,
            separators=["\n\n", "\n", ". ", " ", ""],
        )

        # Chia parent → child chunks
        self._child_splitter = RecursiveCharacterTextSplitter(
            chunk_size=child_chunk_size,
            chunk_overlap=child_chunk_overlap,
            separators=["\n\n", "\n", ". ", " ", ""],
        )

    def chunk(self, document: Document) -> list[tuple[Chunk, list[Chunk]]]:
        """Trả về danh sách tuple (parent_chunk, [child_chunks]).

        Mỗi tuple gồm:
            - parent_chunk: Chunk đại diện toàn bộ một section (hoặc phần section).
            - child_chunks: Danh sách chunk nhỏ bên trong section đó.

        Metadata mỗi chunk (parent + child) bao gồm:
            - section_title: tiêu đề heading
            - subject, topics, difficulty_level, bloom_level, has_code: sinh bởi LLM

        Child chunks có parent_id trỏ về ID của parent chunk tương ứng.

        Args:
            document: LangChain Document với page_content là Markdown.

        Returns:
            Danh sách các tuple (parent_chunk, list[child_chunk]).
        """
        doc_id = document.metadata.get("filename", "unknown")

        # Bước 1: Tách theo heading → sections
        header_splits = self._header_splitter.split_text(document.page_content)

        result: list[tuple[Chunk, list[Chunk]]] = []

        for section_doc in header_splits:
            section_title = MarkdownSectionChunker._build_section_title(
                section_doc.metadata
            )
            section_text = section_doc.page_content

            # Bước 2: Nếu section quá dài → chia thành nhiều parent chunks
            if len(section_text) > self.parent_chunk_size:
                parent_texts = self._parent_splitter.split_text(section_text)
            else:
                parent_texts = [section_text]

            # Bước 3: Với mỗi parent → tạo child chunks
            for parent_text in parent_texts:
                parent_id = str(uuid.uuid4())

                parent_chunk = Chunk(
                    id=parent_id,
                    content=parent_text,
                    section_title=section_title,
                    parent_id=None,
                    doc_id=doc_id,
                    metadata={**document.metadata, "section_title": section_title},
                )

                child_texts = self._child_splitter.split_text(parent_text)
                child_chunks = [
                    Chunk(
                        id=str(uuid.uuid4()),
                        content=child_text,
                        section_title=section_title,
                        parent_id=parent_id,
                        doc_id=doc_id,
                        metadata={**document.metadata, "section_title": section_title},
                    )
                    for child_text in child_texts
                ]

                result.append((parent_chunk, child_chunks))

        # Bước 4: Sinh metadata LLM cho tất cả chunks (parent + children)
        all_chunks: list[Chunk] = []
        for parent_chunk, child_chunks in result:
            all_chunks.append(parent_chunk)
            all_chunks.extend(child_chunks)

        logger.info("Generating LLM metadata for %d chunks...", len(all_chunks))
        for chunk_obj in all_chunks:
            _enrich_metadata(chunk_obj, self._metadata_generator)

        return result
    
if __name__ == "__main__":
    from src.modules.content.ingestion.loader import load_document
    import pprint
    
    document = load_document(file_path="/home/nguyen-thanh-dat/Documents/VinUni/C2-App-164/ai-service/src/modules/content/ingestion/test.md")
    chunker = ParentChildChunker(metadata_generator=None)
    
    res = chunker.chunk(document)
    for i in range(len(res)):
        print(f'Chunk thứ {i}: ')
        pprint.pprint(res[i])
