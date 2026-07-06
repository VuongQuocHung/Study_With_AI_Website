"""Entry point — chatbot RAG dùng qua terminal, gọi trực tiếp RAGEngine.

Usage:
    python main.py
    python main.py --student-id sv_01
"""

from __future__ import annotations

import argparse
import asyncio
from uuid import uuid4

from src.modules.content.rag_engine import RAGEngine

_EXIT_COMMANDS = {"exit", "quit", ":q"}


async def _chat_loop(engine: RAGEngine, student_id: str) -> None:
    """Vòng lặp đọc câu hỏi từ terminal và in câu trả lời từ RAGEngine.

    Args:
        engine: RAGEngine đã khởi tạo.
        student_id: Định danh sinh viên dùng để cá nhân hóa câu trả lời.
    """
    print(f"RAG Chatbot — student_id='{student_id}'. Gõ 'exit' để thoát.\n")
    session_id = str(uuid4())

    while True:
        try:
            question = input("Bạn> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nTạm biệt!")
            break

        if not question:
            continue

        if question.lower() in _EXIT_COMMANDS:
            print("Tạm biệt!")
            break

        try:
            chunks: list[str] = []
            async for token in engine.answer_stream(
                student_id, question, session_id=session_id
            ):
                chunks.append(token)
            answer = "".join(chunks)
        except Exception as exc:
            print(f"[Lỗi] {exc}\n")
            continue

        print(f"\nBot> {answer}\n")


def _main() -> None:
    parser = argparse.ArgumentParser(
        description="Chat với RAG chatbot qua terminal.",
    )
    parser.add_argument(
        "--student-id", default="guest",
        help="Định danh sinh viên (dùng để cá nhân hóa câu trả lời). Mặc định 'guest'.",
    )
    args = parser.parse_args()

    engine = RAGEngine()
    asyncio.run(_chat_loop(engine, args.student_id))


if __name__ == "__main__":
    _main()
