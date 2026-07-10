#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Track A — answerable silver via the RAGAS knowledge-graph Testset Generator.

Design of record: eval/docs/silver_design.md (Part A).

This is RUNNABLE MACHINERY, not run in CI. It needs:
    pip install ragas langchain-openai
    OPENAI_API_KEY in the environment (or ai-service/.env)
and it incurs real OpenAI cost (embeddings + a strong generator LLM), then a
HUMAN FILTER pass. It is the user's step, analogous to how the gold seed's chunk
labels needed the live index.

What it does (per eval/docs/silver_design.md §A.3):
  1. Loads the frozen CHILD chunks from eval/data/corpus_snapshot.jsonl and wraps
     each as a langchain Document carrying {chunk_id, subject, parent_id}.
  2. Drops the known Stage-1 gaps (Unknown subject, empty topics) so silver only
     covers what is actually retrievable.
  3. Builds the RAGAS testset PER SUBJECT (so the two DSA textbooks don't dominate)
     with:
       - embeddings MATCHED to the RAG system (settings.embedding_model),
       - a strong VN-capable generator LLM (default gpt-4o; override with --model),
       - a Vietnamese-student persona,
       - query_distribution ~0.6 single-hop / 0.4 multi-hop.
  4. Maps each sample's reference_contexts back to real child chunk_ids (lineage)
     and emits gold-schema items: expected_behavior="answer", provenance="ragas:*",
     verified=false.
  5. Auto-rejects cheap failures (empty/unmapped contexts, answer-leakage,
     too-short question). Survivors still require the human filter + validate_silver.py.

Usage
-----
  python scripts/eval/build_silver_ragas.py                 # ~70 raw/subject, all subjects
  python scripts/eval/build_silver_ragas.py --per-subject 70 --model gpt-4o
  python scripts/eval/build_silver_ragas.py --subjects ctdl,csdl   # subset while piloting

Output: eval/data/silver_ragas.jsonl  (then human-filter, then validate_silver.py)
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SNAPSHOT = REPO / "eval" / "data" / "corpus_snapshot.jsonl"
OUT = REPO / "eval" / "data" / "silver_ragas.jsonl"

# Keep the RAG system's embedding model as the single source of truth.
try:  # pragma: no cover - convenience import
    sys.path.insert(0, str(REPO / "ai-service"))
    from src.modules.content.core.config import get_settings  # type: ignore

    _S = get_settings()
    EMBEDDING_MODEL = _S.embedding_model
    EMBEDDING_DIM = _S.embedding_dimension
except Exception:  # settings not importable from this context — fall back to the pinned defaults
    EMBEDDING_MODEL = "text-embedding-3-small"
    EMBEDDING_DIM = 1536

SUBJECT_ALIASES = {
    "ctdl": "Cấu trúc dữ liệu và giải thuật",
    "csdl": "Cơ sở dữ liệu",
    "mang": "Mạng máy tính",
    "oop": "Lập trình hướng đối tượng",
    "hdh": "Hệ điều hành",
}
# Stage-1 known-bad subject label; excluded from seeding.
UNKNOWN_SUBJECT = "Chưa xác định"

VN_PERSONA_NAME = "Sinh viên ôn thi"
VN_PERSONA_DESC = (
    "Một sinh viên đại học ngành CNTT đang ôn tập cho kỳ thi. Đặt câu hỏi tự nhiên "
    "bằng tiếng Việt về khái niệm, cách hoạt động, so sánh và ví dụ trong giáo trình."
)


def load_children(min_chars: int) -> list[dict]:
    """Frozen child chunks, minus the Stage-1 gaps (Unknown subject / empty topics)."""
    rows: list[dict] = []
    with SNAPSHOT.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            r = json.loads(line)
            if r.get("chunk_type") != "child":
                continue
            if (r.get("subject") or "").strip() in ("", UNKNOWN_SUBJECT):
                continue
            if not (r.get("topics") or []):
                continue  # empty-topics chunks are a known enrichment gap
            if (r.get("char_len") or 0) < min_chars:
                continue
            rows.append(r)
    return rows


def require_ragas():
    try:
        from langchain_openai import ChatOpenAI, OpenAIEmbeddings  # noqa: F401
        from ragas.llms import LangchainLLMWrapper  # noqa: F401
        from ragas.embeddings import LangchainEmbeddingsWrapper  # noqa: F401
        from ragas.testset import TestsetGenerator  # noqa: F401
    except Exception as e:  # pragma: no cover
        sys.exit(
            "RAGAS machinery is not installed.\n"
            f"  import error: {e}\n"
            "  install with:  pip install ragas langchain-openai\n"
            "  and set OPENAI_API_KEY (or put it in ai-service/.env).\n"
            "See eval/docs/silver_design.md §A.6."
        )


def build_docs(children: list[dict]):
    from langchain_core.documents import Document

    docs = []
    for r in children:
        docs.append(
            Document(
                page_content=r["content"],
                metadata={
                    "chunk_id": r["chunk_id"],
                    "subject": r.get("subject"),
                    "parent_id": r.get("parent_id"),
                    "section_title": r.get("section_title"),
                },
            )
        )
    return docs


def make_generator(model: str):
    from langchain_openai import ChatOpenAI, OpenAIEmbeddings
    from ragas.llms import LangchainLLMWrapper
    from ragas.embeddings import LangchainEmbeddingsWrapper
    from ragas.testset import TestsetGenerator

    llm = LangchainLLMWrapper(ChatOpenAI(model=model, temperature=0.4))
    # Embeddings MATCHED to the RAG system (locked decision #1).
    emb = LangchainEmbeddingsWrapper(
        OpenAIEmbeddings(model=EMBEDDING_MODEL, dimensions=EMBEDDING_DIM)
    )
    return TestsetGenerator(llm=llm, embedding_model=emb), llm, emb


def query_distribution(llm):
    """~0.6 single-hop / 0.4 multi-hop (design §A.3)."""
    from ragas.testset.synthesizers import (
        SingleHopSpecificQuerySynthesizer,
        MultiHopAbstractQuerySynthesizer,
        MultiHopSpecificQuerySynthesizer,
    )

    return [
        (SingleHopSpecificQuerySynthesizer(llm=llm), 0.6),
        (MultiHopSpecificQuerySynthesizer(llm=llm), 0.25),
        (MultiHopAbstractQuerySynthesizer(llm=llm), 0.15),
    ]


def vn_personas():
    from ragas.testset.persona import Persona

    return [Persona(name=VN_PERSONA_NAME, role_description=VN_PERSONA_DESC)]


def _norm(s: str) -> str:
    return " ".join((s or "").split()).lower()


def map_contexts_to_chunk_ids(contexts: list[str], content_index: dict[str, str]) -> list[str]:
    """Recover child chunk_ids from RAGAS reference_contexts by content match.

    content_index maps normalized-chunk-content -> chunk_id. RAGAS may lightly
    reshape node text, so we try exact match then containment both directions.
    Unmapped contexts yield [] and the item is auto-rejected downstream.
    """
    ids: list[str] = []
    for ctx in contexts or []:
        nctx = _norm(ctx)
        hit = content_index.get(nctx)
        if hit is None:
            for ncontent, cid in content_index.items():
                if nctx and (nctx in ncontent or ncontent in nctx):
                    hit = cid
                    break
        if hit and hit not in ids:
            ids.append(hit)
    return ids


def auto_reject(question: str, reference: str, chunk_ids: list[str], chunk_text: dict[str, str]) -> str | None:
    """Return a rejection reason or None if the item passes cheap gates."""
    if not chunk_ids:
        return "no chunk_id mapped from reference_contexts"
    if len((question or "").strip()) < 15:
        return "question too short"
    nref = _norm(reference)
    if len(nref) < 10:
        return "reference too short"
    # answer-leakage: reference is a near-verbatim substring of a source chunk
    for cid in chunk_ids:
        if nref and nref in _norm(chunk_text.get(cid, "")):
            return "reference is near-verbatim of a source chunk (leakage)"
    return None


def subject_to_id_prefix(subject: str) -> str:
    for alias, full in SUBJECT_ALIASES.items():
        if full == subject:
            return alias
    return "sub"


def generate_for_subject(gen, llm, subject: str, docs, size: int, personas):
    from ragas.testset.transforms import default_transforms, apply_transforms
    from ragas.testset.graph import KnowledgeGraph, Node, NodeType

    # Build a KG from this subject's docs so node properties keep chunk_id lineage.
    kg = KnowledgeGraph()
    for d in docs:
        kg.nodes.append(
            Node(
                type=NodeType.DOCUMENT,
                properties={
                    "page_content": d.page_content,
                    "document_metadata": d.metadata,
                },
            )
        )
    transforms = default_transforms(documents=list(docs), llm=llm, embedding_model=gen.embedding_model)
    apply_transforms(kg, transforms)

    gen.knowledge_graph = kg
    gen.persona_list = personas
    return gen.generate(testset_size=size, query_distribution=query_distribution(llm))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--per-subject", type=int, default=70, help="raw items to generate per subject (default 70)")
    ap.add_argument("--model", default="gpt-4o", help="generator LLM (default gpt-4o; do NOT use gpt-4o-mini)")
    ap.add_argument("--subjects", default="", help="comma aliases to limit (ctdl,csdl,mang,oop,hdh); default all")
    ap.add_argument("--min-chars", type=int, default=200, help="skip child chunks shorter than this")
    args = ap.parse_args()

    require_ragas()

    subjects = (
        [SUBJECT_ALIASES[a.strip()] for a in args.subjects.split(",") if a.strip()]
        if args.subjects
        else list(SUBJECT_ALIASES.values())
    )

    children = load_children(args.min_chars)
    print(f"loaded {len(children)} usable child chunks | embedding={EMBEDDING_MODEL} dim={EMBEDDING_DIM}")
    print(f"generator model={args.model} | per-subject={args.per_subject} | subjects={len(subjects)}")

    gen, llm, _emb = make_generator(args.model)
    personas = vn_personas()

    items: list[dict] = []
    for subject in subjects:
        subj_children = [r for r in children if r.get("subject") == subject]
        if not subj_children:
            print(f"  ! no chunks for {subject}, skipping")
            continue
        content_index = {_norm(r["content"]): r["chunk_id"] for r in subj_children}
        chunk_text = {r["chunk_id"]: r["content"] for r in subj_children}
        docs = build_docs(subj_children)

        print(f"\n== {subject} : {len(subj_children)} chunks -> {args.per_subject} raw ==")
        dataset = generate_for_subject(gen, llm, subject, docs, args.per_subject, personas)

        prefix = subject_to_id_prefix(subject)
        kept = rejected = 0
        for i, sample in enumerate(dataset.to_list()):
            q = sample.get("user_input") or sample.get("question") or ""
            ref = sample.get("reference") or ""
            ctxs = sample.get("reference_contexts") or []
            synth = sample.get("synthesizer_name", "")
            chunk_ids = map_contexts_to_chunk_ids(ctxs, content_index)
            reason = auto_reject(q, ref, chunk_ids, chunk_text)
            if reason:
                rejected += 1
                continue
            category = "multi_hop" if len(chunk_ids) >= 2 else "single_hop"
            items.append(dict(
                id=f"slv-{prefix}-{kept + 1:03d}",
                subject=subject,
                question=q.strip(),
                reference_answer=ref.strip(),
                intent="explain",           # coarse default; human filter refines
                difficulty="medium",         # coarse default; human filter refines
                category=category,
                expected_behavior="answer",
                language="vi",
                length_class="normal",
                ground_truth_chunk_ids=chunk_ids,
                provenance=f"ragas:{synth}" if synth else "ragas",
                verified=False,
            ))
            kept += 1
        print(f"   kept={kept}  auto-rejected={rejected}")

    with OUT.open("w", encoding="utf-8") as f:
        for it in items:
            f.write(json.dumps(it, ensure_ascii=False) + "\n")
    print(f"\nwrote {len(items)} raw silver items -> {OUT}")
    print("NEXT: human-filter (accept/edit/reject, refine intent+difficulty), then:")
    print("      python scripts/eval/validate_silver.py eval/data/silver_ragas.jsonl")


if __name__ == "__main__":
    main()
