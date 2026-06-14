# embedding package — CLIP-based text + image embedding & Gemini embedding
from content.embedding.clip_embedder import EmbeddingProvider
from content.embedding.gemini_embedder import GeminiEmbeddingProvider

__all__ = ["EmbeddingProvider", "GeminiEmbeddingProvider"]
