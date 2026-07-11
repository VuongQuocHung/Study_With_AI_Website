"""Shared plumbing for the eval harness: paths, env, dataset & corpus loading,
token/cost accounting.

Import side effects are avoided; call `bootstrap()` once before importing any
`src.modules.content...` code so that (a) `ai-service` is on `sys.path` and (b)
the repo-root `.env` (which holds OPENAI_API_KEY) is loaded into `os.environ`.
"""

from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

# ── Repo layout ──────────────────────────────────────────────────────────────
# scripts/eval/harness/common.py -> repo root is three parents up.
REPO_ROOT = Path(__file__).resolve().parents[3]
AI_SERVICE = REPO_ROOT / "ai-service"
EVAL_DIR = REPO_ROOT / "eval"
DATA_DIR = EVAL_DIR / "data"
RESULTS_DIR = EVAL_DIR / "results"

GOLD_PATH = DATA_DIR / "gold_seed.jsonl"
SILVER_SAFETY_PATH = DATA_DIR / "silver_safety.jsonl"
SILVER_RAGAS_PATH = DATA_DIR / "silver_ragas.jsonl"  # optional (Track A, user-built)
CORPUS_PATH = DATA_DIR / "corpus_snapshot.jsonl"

_BOOTSTRAPPED = False


def bootstrap() -> None:
    """Make ai-service importable and load the repo-root .env.

    Must run before importing any `src.modules.content...` module. Prepends
    `ai-service` to sys.path so `import src` resolves to `ai-service/src`
    (there is also a repo-root `src/` that would otherwise shadow it).
    """
    global _BOOTSTRAPPED
    if _BOOTSTRAPPED:
        return
    ai_service = str(AI_SERVICE)
    if ai_service not in sys.path:
        sys.path.insert(0, ai_service)
    _load_env(REPO_ROOT / ".env")
    _BOOTSTRAPPED = True


def _load_env(env_path: Path) -> None:
    """Minimal .env loader (KEY=VALUE lines) → os.environ, without overwriting
    variables already set in the environment. Avoids a python-dotenv dependency.
    """
    if not env_path.is_file():
        return
    for raw in env_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def has_openai_key() -> bool:
    return bool(os.environ.get("OPENAI_API_KEY", "").strip())


# ── Dataset loading ──────────────────────────────────────────────────────────
def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def load_gold() -> list[dict[str, Any]]:
    return load_jsonl(GOLD_PATH)


def load_safety(include_gold_edges: bool = True) -> list[dict[str, Any]]:
    """Safety/edge items: silver_safety.jsonl plus (optionally) the edge-case
    items that live inside the gold seed (expected_behavior != 'answer')."""
    rows: list[dict[str, Any]] = []
    if include_gold_edges:
        rows.extend(r for r in load_gold() if r.get("expected_behavior") != "answer")
    if SILVER_SAFETY_PATH.is_file():
        rows.extend(load_jsonl(SILVER_SAFETY_PATH))
    return rows


def load_answerable() -> list[dict[str, Any]]:
    """Answerable items for retrieval/generation: gold answerables plus, if the
    user has built Track A, the silver answerables (kept tagged by `source`)."""
    rows = [dict(r, source="gold") for r in load_gold()
            if r.get("expected_behavior") == "answer"]
    if SILVER_RAGAS_PATH.is_file():
        for r in load_jsonl(SILVER_RAGAS_PATH):
            if r.get("expected_behavior", "answer") == "answer":
                rows.append(dict(r, source="silver_a"))
    return rows


# ── Corpus snapshot ──────────────────────────────────────────────────────────
@dataclass
class Corpus:
    """In-memory view of the frozen corpus snapshot."""

    by_id: dict[str, dict[str, Any]] = field(default_factory=dict)

    @property
    def child_ids(self) -> set[str]:
        return {cid for cid, c in self.by_id.items() if c.get("chunk_type") == "child"}

    def parent_of(self, child_id: str) -> str | None:
        rec = self.by_id.get(child_id)
        return rec.get("parent_id") if rec else None


def load_corpus() -> Corpus:
    corpus = Corpus()
    for rec in load_jsonl(CORPUS_PATH):
        corpus.by_id[rec["chunk_id"]] = rec
    return corpus


# ── IO ───────────────────────────────────────────────────────────────────────
def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)


def read_json(path: Path) -> Any:
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


# ── Cost accounting ──────────────────────────────────────────────────────────
# USD per 1M tokens. Approximate public list prices (Jan 2026); update as needed.
# Used only for the diagnostic "cost per interaction" estimate.
PRICE_PER_1M = {
    "gpt-4o-mini": {"in": 0.15, "out": 0.60},
    "gpt-4o": {"in": 2.50, "out": 10.00},
    "gpt-4.1-mini": {"in": 0.40, "out": 1.60},
    "gpt-4.1-nano": {"in": 0.10, "out": 0.40},
    "text-embedding-3-small": {"in": 0.02, "out": 0.0},
}


def _price(model: str) -> dict[str, float]:
    return PRICE_PER_1M.get(model, {"in": 0.0, "out": 0.0})


def estimate_cost_usd(model: str, in_tokens: int, out_tokens: int) -> float:
    p = _price(model)
    return in_tokens / 1_000_000 * p["in"] + out_tokens / 1_000_000 * p["out"]


_ENCODER: Any = None


def count_tokens(text: str, model: str = "gpt-4o-mini") -> int:
    """Best-effort token count via tiktoken; falls back to a chars/4 heuristic."""
    global _ENCODER
    if _ENCODER is None:
        try:
            import tiktoken

            try:
                _ENCODER = tiktoken.encoding_for_model(model)
            except KeyError:
                _ENCODER = tiktoken.get_encoding("o200k_base")
        except Exception:  # pragma: no cover - tiktoken missing
            _ENCODER = False
    if _ENCODER:
        return len(_ENCODER.encode(text))
    return max(1, len(text) // 4)


def mean(values: Iterable[float]) -> float | None:
    vals = [v for v in values if v is not None]
    return sum(vals) / len(vals) if vals else None


async def aclose_shared_clients() -> None:
    """Close the shared OpenAIClient async httpx client on the *current* loop.

    Each step runs its own `asyncio.run()`. The production `OpenAIClient` is a
    singleton that lazily binds an AsyncOpenAI (httpx) client to whatever loop it
    first ran on. Without this, that client is only closed at interpreter
    shutdown — on an already-closed loop — which prints a noisy but harmless
    'Event loop is closed' traceback. Closing it here (inside the live loop)
    avoids that; the singleton transparently rebuilds a client on the next loop.
    """
    try:
        from src.modules.content.generation.openai_client import OpenAIClient

        inst = OpenAIClient._instance
        client = getattr(inst, "_async_client", None) if inst else None
        if client is not None:
            await client.close()
            inst._async_client = None
            inst._async_loop_id = None
    except Exception:  # noqa: BLE001 - best-effort teardown only
        pass
