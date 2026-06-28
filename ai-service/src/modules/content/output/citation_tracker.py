from __future__ import annotations

from src.modules.content.models.schemas import SearchResult


def extract_citations(
    answer: str, source_chunks: list[SearchResult]
) -> list[dict]:
    """Map tung phan cua cau tra loi ve chunk nguon tuong ung.

    Tai sao can: Sinh vien va giao vien can biet thong tin den tu dau.
    Cung huu ich de debug khi xay ra hallucination.

    Chien luoc: Yeu cau Gemini xac dinh doan nao trong answer
    tuong ung voi chunk nao trong source_chunks.

    Args:
        answer: Cau tra loi duoc sinh ra boi Gemini.
        source_chunks: Cac chunk da dung lam context.

    Returns:
        List dict, moi item co:
        - text_snippet (str): Doan text trong answer.
        - source_chunk_id (str): ID cua chunk nguon.
        - source_file (str): Duong dan file goc.
        - section_title (str): Tieu de section chua chunk.
    """
    pass
