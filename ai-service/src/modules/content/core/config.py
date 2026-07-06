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
