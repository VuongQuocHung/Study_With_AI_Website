"""AI Service — FastAPI Application Entry Point."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.api.bkt_router import router as bkt_router
from src.api.fsrs_router import router as fsrs_router
from src.api.content_router import router as content_router
from src.api.exam_router import router as exam_router
from src.api.assessment_router import router as assessment_router
from src.core.config import settings

app = FastAPI(
    title="AI Learning Service",
    description="Hệ thống AI hỗ trợ học tập sinh viên PTIT",
    version="1.0.0",
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routers
app.include_router(bkt_router, prefix="/api/v1/bkt", tags=["BKT — Theo dõi kiến thức"])
app.include_router(fsrs_router, prefix="/api/v1/fsrs", tags=["FSRS — Lập lịch ôn tập"])
app.include_router(content_router, prefix="/api/v1/content", tags=["Content — Sinh nội dung & Q&A"])
app.include_router(exam_router, prefix="/api/v1/exam", tags=["Exam — Sinh đề thi"])
app.include_router(assessment_router, prefix="/api/v1/assessment", tags=["Assessment — Đánh giá năng lực đầu vào"])


@app.get("/health")
async def health_check():
    return {"status": "ok", "service": "ai-service"}
