"""Content API Router — Content generation and Q&A endpoints.

TODO: Rewire to the new RAG scaffold:
    - content.rag_engine.RAGEngine.answer_question()
    - content.rag_engine.RAGEngine.generate_study_content()
"""

from fastapi import APIRouter

router = APIRouter()


@router.post("/generate")
async def generate_content():
    """Generate lesson content for a topic.

    TODO: Integrate with RAGEngine.generate_study_content()
    """
    return {"status": "not_implemented", "message": "Pending RAG engine integration"}


@router.post("/ask")
async def ask_question():
    """Answer a student's question using RAG.

    TODO: Integrate with RAGEngine.answer_question()
    """
    return {"status": "not_implemented", "message": "Pending RAG engine integration"}

