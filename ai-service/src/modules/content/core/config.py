from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent
PROJECT_ROOT = BASE_DIR.parent.parent
ENV_FILE_PATH = PROJECT_ROOT / ".env"

class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ENV_FILE_PATH,
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # App
    app_env: Literal["development", "production"] = "development"
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    secret_key: str = Field(default="")
    allowed_origins: list[str] = ["http://localhost:5173"]

    # LLM
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    # gemini_api_key: str = ""                    # không dùng, giữ lại để chuyển đổi sau
    # gemini_model: str = "gemini-2.5-flash"       # không dùng, giữ lại để chuyển đổi sau

    # Embedding
    embedding_model: str = "text-embedding-3-small"
    embedding_dimension: int = 1536
    embedding_batch_size: int = 100

    # Qdrant
    qdrant_url: str = ""
    qdrant_api_key: str = ""
    qdrant_collection_name: str = "rag-learning"

    # BM25
    bm25_store_path: str = "./data/bm25_index"

    # Reranker
    reranker_provider: Literal["cohere", "jina"] = "cohere"
    cohere_api_key: str = ""
    cohere_rerank_model: str = "rerank-v3.5"
    jina_api_key: str = ""
    jina_rerank_model: str = "jina-reranker-v2-base-multilingual"
    rerank_top_n: int = 5
    # Chỉ giữ lại chunk có relevance_score >= ngưỡng này sau khi rerank.
    # Điểm rerank nằm trong [0, 1]; đặt 0.0 để tắt lọc.
    rerank_score_threshold: float = Field(default=0.0, ge=0.0, le=1.0)

    # Retrieval
    retrieval_top_k: int = 5
    # Hệ số "lấy dư" ở các bước trung gian: lấy rộng candidate rồi lọc dần
    # qua fusion/rerank. Đặt =1 để tắt việc mở rộng.
    # pipeline: search_top_k = top_k * retrieval_search_multiplier
    retrieval_search_multiplier: int = Field(default=3, ge=1)
    # hybrid: semantic_top_k = top_k * hybrid_semantic_multiplier
    hybrid_semantic_multiplier: int = Field(default=2, ge=1)
    # pipeline: số candidate đưa vào rerank = rerank_top_n * rerank_candidate_multiplier
    rerank_candidate_multiplier: int = Field(default=2, ge=1)

    # Web Search (Tavily)
    tavily_api_key: str = ""
    tavily_search_depth: Literal["basic", "advanced"] = "basic"
    tavily_max_results: int = 5

    # Chunking
    default_chunk_size: int = Field(default=512, ge=64)
    default_chunk_overlap: int = Field(default=50, ge=0)

    # Guardrails (chỉ áp dụng cho luồng QA của sinh viên)
    # Bật/tắt toàn bộ input guardrail. Tắt = trả lời như cũ, không kiểm duyệt.
    guardrail_enabled: bool = True
    # Giới hạn độ dài câu hỏi (ký tự). Dài hơn -> từ chối để chặn prompt-bomb.
    guardrail_max_question_chars: int = 2000
    # Câu hỏi ngắn hơn ngưỡng này (sau strip) coi như rỗng -> yêu cầu nhập lại.
    guardrail_min_question_chars: int = 2
    # Bật lớp moderation (OpenAI Moderation API — miễn phí) để chặn nội dung
    # nguy hiểm/độc hại trước khi gọi generation.
    guardrail_use_moderation: bool = True
    guardrail_moderation_model: str = "omni-moderation-latest"
    # Bật LLM-judge phát hiện prompt-injection + kiểm tra tính liên quan học tập.
    # Tắt để tiết kiệm quota (chỉ giữ deterministic checks + moderation).
    guardrail_use_llm_judge: bool = True
    guardrail_judge_model: str = "gpt-4o-mini"

    # Output guardrail (HẬU KIỂM câu trả lời QA — chạy SAU khi stream xong).
    #
    # TẮT MẶC ĐỊNH: do câu trả lời được stream token-by-token, halu check chỉ
    # chạy được post-hoc (khi câu trả lời đã hiển thị) nên không chặn được gì,
    # chỉ nối cảnh báo — giá trị thấp mà vẫn tốn quota + giữ stream mở thêm vài
    # giây. Moderation output cũng vậy. Đặt master switch = False.
    #
    # Toàn bộ code output guard vẫn giữ lại; bật lại bằng cách đặt cờ này = True
    # (có thể bật riêng từng lớp qua use_hallucination / use_moderation bên dưới).
    output_guardrail_enabled: bool = False
    # Halu/grounding check: so câu trả lời với chunk nguồn để phát hiện bịa.
    output_guard_use_hallucination: bool = True
    # Tỉ lệ lấy mẫu halu check [0..1]: 1.0 = kiểm mọi câu; giảm để tiết kiệm quota
    # (vd 0.2 = chỉ kiểm 20% câu trả lời một cách ngẫu nhiên).
    output_guard_hallucination_sample_rate: float = Field(default=1.0, ge=0.0, le=1.0)
    # Moderation trên output (OpenAI Moderation API — miễn phí).
    output_guard_use_moderation: bool = True
    # True = nối cảnh báo vào cuối câu trả lời khi phát hiện vấn đề.
    # False = chỉ log, không hiển thị gì cho người dùng (thuần observability).
    output_guard_append_warning: bool = True
    # Citation validation (DETERMINISTIC, ~0ms, không tốn quota): kiểm số trích
    # dẫn [n] trong câu trả lời có khớp số chunk thật không. Chạy ĐỘC LẬP với
    # master switch ở trên (không dính vấn đề streaming vì chi phí ~0).
    output_guard_validate_citations: bool = True
    # Phát hiện câu trả lời rỗng / bị cắt giữa chừng (DETERMINISTIC, ~0ms).
    output_guard_detect_empty_truncation: bool = True
    # Phát hiện đoạn system prompt lọt vào output (DETERMINISTIC, ~0ms).
    output_guard_detect_prompt_leak: bool = True

    # Logging
    log_level: str = "INFO"

    @field_validator("allowed_origins", mode="before")
    @classmethod
    def parse_origins(cls, v: str | list[str]) -> list[str]:
        if isinstance(v, str):
            return [o.strip() for o in v.split(",")]
        return v

    @field_validator("bm25_store_path", mode="after")
    @classmethod
    def resolve_bm25_path(cls, v: str) -> str:
        path = Path(v)
        if not path.is_absolute():
            path = PROJECT_ROOT / path
        return str(path)

@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
