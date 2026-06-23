"""Document loader — chuyển mọi định dạng file về Markdown rồi tạo LangChain Document.

Chiến lược:
    1. Nhận file đầu vào (PDF, DOCX, DOC, HTML, TXT, MD)
    2. Sử dụng Docling (IBM) để convert về Markdown — giữ nguyên headings,
       tables, lists, và chuyển công thức toán học thành LaTeX
    3. Gói Markdown text vào langchain_core.documents.Document

Thư viện chính:
    - docling: Convert PDF, DOCX, HTML → Markdown (preserve structure + LaTeX math)
    - File .txt/.md: đọc trực tiếp (đã sẵn định dạng plaintext/Markdown)
"""

from __future__ import annotations

from pathlib import Path

from langchain_core.documents import Document

# Các đuôi file được hỗ trợ
SUPPORTED_EXTENSIONS: set[str] = {".pdf", ".doc", ".docx", ".html", ".txt", ".md"}

# Các định dạng cần Docling để convert sang Markdown
_DOCLING_EXTENSIONS: set[str] = {".pdf", ".doc", ".docx", ".html"}


def load_document(file_path: str) -> Document:
    """Chuyển file về Markdown rồi trả về LangChain Document.

    Luồng xử lý:
        1. Validate file tồn tại và định dạng được hỗ trợ
        2. Nếu file là .txt/.md → đọc trực tiếp
        3. Nếu file là .pdf/.docx/.doc/.html → dùng Docling convert sang Markdown
           (giữ nguyên #/##/### headings, tables, và chuyển math → LaTeX)
        4. Gói nội dung Markdown vào LangChain Document với metadata

    Metadata của Document chứa:
        - filename: Tên file gốc (VD: "lecture_notes.pdf")
        - filepath: Đường dẫn tuyệt đối đến file gốc
        - file_type: Loại file gốc không có dấu chấm (VD: "pdf", "docx")

    Args:
        file_path: Đường dẫn tuyệt đối hoặc tương đối đến file cần load.

    Returns:
        LangChain Document với page_content là nội dung Markdown
        và metadata chứa filename, filepath, file_type.

    Raises:
        FileNotFoundError: Nếu file không tồn tại.
        ValueError: Nếu định dạng file không được hỗ trợ hoặc file rỗng.

    Examples:
        >>> doc = load_document("lecture_notes.pdf")
        >>> print(doc.metadata["filename"])
        'lecture_notes.pdf'
        >>> # page_content là Markdown, headings được giữ nguyên
        >>> print(doc.page_content[:50])
        '# Chapter 1: Introduction\\n\\nData structures are...'
    """
    path = Path(file_path)

    # --- Validate file tồn tại ---
    if not path.is_file():
        raise FileNotFoundError(f"File không tồn tại: {file_path}")

    # --- Lấy đuôi file (lowercase) ---
    ext = path.suffix.lower()

    if ext not in SUPPORTED_EXTENSIONS:
        raise ValueError(
            f"Định dạng '{ext}' không được hỗ trợ. "
            f"Chỉ hỗ trợ: {', '.join(sorted(SUPPORTED_EXTENSIONS))}"
        )

    # --- Chuyển về Markdown ---
    if ext in _DOCLING_EXTENSIONS:
        markdown_content = _convert_to_markdown(path)
    else:
        # .txt và .md → đọc trực tiếp
        markdown_content = path.read_text(encoding="utf-8")

    if not markdown_content or not markdown_content.strip():
        raise ValueError(f"File không chứa nội dung text: {file_path}")

    folder_name = path.parent.name
    # --- Tạo LangChain Document ---
    return Document(
        page_content=markdown_content,
        metadata={
            "filename": path.name,
            "filepath": str(path.resolve()),
            "id_subject": folder_name
            # "file_type": ext.lstrip("."),
        },
    )


def _convert_to_markdown(path: Path) -> str:
    """Convert file (PDF, DOCX, DOC, HTML) sang Markdown bằng Docling.

    Docling sử dụng deep learning models để:
        - Phân tích layout document (DocLayNet)
        - Giữ nguyên cấu trúc headings (#, ##, ###, ...)
        - Chuyển đổi bảng sang Markdown table
        - Chuyển đổi công thức toán học sang LaTeX ($...$, $$...$$)

    Args:
        path: Đường dẫn đến file cần convert.

    Returns:
        Nội dung file đã được convert sang Markdown string.

    Raises:
        RuntimeError: Nếu Docling không thể convert file.
    """
    from docling.document_converter import DocumentConverter

    try:
        converter = DocumentConverter()
        result = converter.convert(str(path))
        
        markdown_content = result.document.export_to_markdown()
        test_output_path = path.with_name(f"{path.stem}_test_output.md")
        test_output_path.write_text(markdown_content, encoding="utf-8")
        print(f"\n[TEST] Đã xuất file markdown dùng để test tại: {test_output_path.resolve()}\n")
        
        return result.document.export_to_markdown()
    except Exception as exc:
        raise RuntimeError(
            f"Docling không thể convert file '{path.name}': {exc}"
        ) from exc
        
        
# if __name__ == "__main__":

#     _convert_to_markdown(
#         path=Path(
#             "/home/nguyen-thanh-dat/Documents/VinUni/C2-App-164/ai-service/raw_data/Operation_System/Bai giang hdh_newformat.pdf"
#         )
#     )