"""Step 1 — Freeze the served corpus into a labelable snapshot.

The RAG chatbot retrieves over chunks whose IDs are UUIDs assigned at ingestion
time (see ``ingestion/chunker.py``). Re-chunking would mint *new* IDs that no
longer match what retrieval returns, so the only faithful snapshot is the one
already inside the built BM25 index (``ai-service/data/bm25_index``) — the same
chunk objects, with the same IDs, that the bot serves.

This script loads that index and exports:

  - ``corpus_snapshot.jsonl``          one JSON object per chunk (labelable unit)
  - ``corpus_snapshot.manifest.json``  provenance + stats for reproducibility

Usage:
    python scripts/eval/export_corpus_snapshot.py \
        --index-path ai-service/data/bm25_index \
        --out-dir eval/data
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys

from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

# Repo root = two levels up from this file (scripts/eval/ -> repo root).
_REPO_ROOT = Path(__file__).resolve().parents[2]
_AI_SERVICE = _REPO_ROOT / "ai-service"

SNAPSHOT_SCHEMA_VERSION = 1


def _load_chunks(index_path: Path):
    """Load Chunk objects from the built BM25 index via the project's loader.

    Reuses ``BM25Index.load`` so legacy-pickle module aliasing is handled the
    same way the running service handles it.
    """
    # ai-service must be importable so ``src.modules.content...`` resolves and
    # the pickled Chunk class can be reconstructed.
    if str(_AI_SERVICE) not in sys.path:
        sys.path.insert(0, str(_AI_SERVICE))

    from src.modules.content.indexing.bm25_index import BM25Index

    index = BM25Index()
    index.load(str(index_path))
    return index.chunks


def _chunk_to_record(chunk) -> dict:
    """Flatten a Chunk into a stable, labelable JSONL record."""
    meta = chunk.metadata or {}
    return {
        "chunk_id": chunk.id,
        "chunk_type": "parent" if chunk.parent_id is None else "child",
        "parent_id": chunk.parent_id,
        "doc_id": chunk.doc_id,
        "source_file": meta.get("source_file", chunk.doc_id),
        "course_folder": meta.get("course_folder"),
        "subject": meta.get("subject"),
        "section_title": chunk.section_title,
        "topics": meta.get("topics", []),
        "difficulty_level": meta.get("difficulty_level"),
        "bloom_level": meta.get("bloom_level"),
        "char_len": len(chunk.content),
        "content": chunk.content,
    }


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _build_manifest(index_path: Path, records: list[dict]) -> dict:
    parents = sum(1 for r in records if r["chunk_type"] == "parent")
    children = len(records) - parents
    return {
        "snapshot_schema_version": SNAPSHOT_SCHEMA_VERSION,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "index_path": str(index_path),
        "index_sha256": _sha256(index_path),
        "index_mtime": datetime.fromtimestamp(
            index_path.stat().st_mtime, tz=timezone.utc
        ).isoformat(),
        "chunker_config": {
            "parent_chunk_size": 2000,
            "child_chunk_size": 500,
            "child_chunk_overlap": 100,
            "note": "Defaults from ai-service IngestionPipeline; rebuild the "
                    "index to change and re-export.",
        },
        "retrievable_unit": "child",
        "retrievable_unit_note": "Child chunks are the retrieved units; parent "
                                 "chunks are returned to the LLM for context. "
                                 "Label ground-truth relevance on child chunks.",
        "totals": {
            "chunks": len(records),
            "parent_chunks": parents,
            "child_chunks": children,
        },
        "by_subject": dict(sorted(Counter(
            r["subject"] for r in records
        ).items(), key=lambda kv: (kv[0] is None, kv[0]))),
        "by_doc": dict(sorted(Counter(r["doc_id"] for r in records).items())),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--index-path",
        default=str(_AI_SERVICE / "data" / "bm25_index"),
        help="Path to the built BM25 index (source of truth for served chunks).",
    )
    parser.add_argument(
        "--out-dir",
        default=str(_REPO_ROOT / "eval" / "data"),
        help="Directory to write the snapshot + manifest into.",
    )
    args = parser.parse_args()

    index_path = Path(args.index_path).resolve()
    out_dir = Path(args.out_dir).resolve()
    if not index_path.is_file():
        print(f"ERROR: BM25 index not found: {index_path}", file=sys.stderr)
        return 1
    out_dir.mkdir(parents=True, exist_ok=True)

    print(f"Loading chunks from {index_path} ...")
    chunks = _load_chunks(index_path)
    records = [_chunk_to_record(c) for c in chunks]

    snapshot_path = out_dir / "corpus_snapshot.jsonl"
    with open(snapshot_path, "w", encoding="utf-8") as f:
        for rec in records:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    manifest = _build_manifest(index_path, records)
    manifest_path = out_dir / "corpus_snapshot.manifest.json"
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    t = manifest["totals"]
    print(f"Wrote {t['chunks']} chunks "
          f"({t['parent_chunks']} parent / {t['child_chunks']} child)")
    print(f"  snapshot: {snapshot_path}")
    print(f"  manifest: {manifest_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
