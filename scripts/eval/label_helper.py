#!/usr/bin/env python3
"""Retrieval-assisted labeling helper for the Step 2 gold seed.

The bottleneck in gold labeling is finding which of the ~8k child chunks
support a given question. This tool runs a lightweight BM25 search over the
frozen corpus snapshot so a human can quickly see candidate chunk_ids,
confirm relevance, and paste the correct ids into gold_seed.jsonl.

It does NOT decide relevance for you — it only surfaces candidates. The human
labeler stays in the loop (that is what makes the set "gold").

Usage
-----
  # Single query
  python scripts/eval/label_helper.py --query "độ phức tạp truy cập mảng" --subject ctdl --topk 8

  # Show the parent context of a candidate (what the LLM would actually see)
  python scripts/eval/label_helper.py --parent <child_chunk_id>

  # Batch: for every draft question, print top-k candidates to review
  python scripts/eval/label_helper.py --batch eval/data/gold_seed.draft.jsonl --topk 6

Subject filter accepts a case-insensitive substring of the Vietnamese subject
name or one of the short aliases: ctdl, csdl, mang, oop, hdh.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from rank_bm25 import BM25Okapi

REPO = Path(__file__).resolve().parents[2]
SNAPSHOT = REPO / "eval" / "data" / "corpus_snapshot.jsonl"

SUBJECT_ALIASES = {
    "ctdl": "Cấu trúc dữ liệu và giải thuật",
    "csdl": "Cơ sở dữ liệu",
    "mang": "Mạng máy tính",
    "oop": "Lập trình hướng đối tượng",
    "hdh": "Hệ điều hành",
}

_token_re = re.compile(r"\w+", re.UNICODE)


def tokenize(text: str) -> list[str]:
    # Vietnamese syllables are whitespace-separated; lowercasing + \w is enough
    # for keyword recall in a human-in-the-loop labeler.
    return _token_re.findall(text.lower())


def load_snapshot() -> list[dict]:
    if not SNAPSHOT.exists():
        sys.exit(f"Corpus snapshot not found: {SNAPSHOT}")
    rows = []
    with SNAPSHOT.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def resolve_subject(subj: str | None) -> str | None:
    if not subj:
        return None
    key = subj.strip().lower()
    if key in SUBJECT_ALIASES:
        return SUBJECT_ALIASES[key]
    return subj  # treat as substring against the full subject name


def build_index(rows: list[dict], subject: str | None, min_chars: int = 0):
    children = [r for r in rows if r["chunk_type"] == "child"]
    if subject:
        s = subject.lower()
        children = [r for r in children if s in (r.get("subject") or "").lower()]
    if min_chars:
        # Screen out trivial chunks (empty code fences, headers, ToC rows) that
        # match on topic tags but carry no answerable content.
        children = [r for r in children if (r.get("char_len") or 0) >= min_chars]
    corpus_tokens = [
        tokenize(" ".join([
            r.get("section_title") or "",
            " ".join(r.get("topics") or []),
            r.get("content") or "",
        ]))
        for r in children
    ]
    return children, BM25Okapi(corpus_tokens)


def preview(text: str, n: int = 160) -> str:
    text = " ".join((text or "").split())
    return text[:n] + ("…" if len(text) > n else "")


def search(rows, query, subject, topk, min_chars=0):
    children, bm25 = build_index(rows, subject, min_chars)
    if not children:
        print("(no child chunks match that subject filter)")
        return
    scores = bm25.get_scores(tokenize(query))
    ranked = sorted(range(len(children)), key=lambda i: scores[i], reverse=True)[:topk]
    print(f"\nQuery: {query!r}   subject={subject or 'ALL'}   candidates={len(children)}\n")
    for rank, i in enumerate(ranked, 1):
        r = children[i]
        print(f"[{rank}] score={scores[i]:.2f}  char_len={r.get('char_len')}  chunk_id={r['chunk_id']}")
        print(f"    subject : {r.get('subject')}")
        print(f"    section : {r.get('section_title')}")
        print(f"    topics  : {r.get('topics')}")
        print(f"    content : {preview(r.get('content'))}")
        print()


def show_parent(rows, child_id):
    by_id = {r["chunk_id"]: r for r in rows}
    child = by_id.get(child_id)
    if not child:
        sys.exit(f"child chunk_id not found: {child_id}")
    print(f"child   {child_id}\n  {preview(child.get('content'), 400)}\n")
    pid = child.get("parent_id")
    if pid and pid in by_id:
        p = by_id[pid]
        print(f"parent  {pid}  (this is what the LLM receives as context)\n")
        print(p.get("content"))
    else:
        print("(no parent_id / parent not in snapshot)")


def batch(rows, draft_path, topk, min_chars=0):
    path = Path(draft_path)
    if not path.exists():
        sys.exit(f"draft file not found: {path}")
    with path.open(encoding="utf-8") as f:
        items = [json.loads(l) for l in f if l.strip()]
    for it in items:
        if it.get("type") in ("out_of_scope", "unanswerable"):
            continue  # no ground-truth chunks expected
        print("=" * 80)
        print(f"{it.get('id')}  [{it.get('subject')}]  {it.get('question')}")
        print(f"currently labeled: {it.get('ground_truth_chunk_ids')}")
        search(rows, it.get("question", ""), resolve_subject(it.get("subject")), topk, min_chars)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--query", help="free-text query to find candidate chunks")
    ap.add_argument("--subject", help="alias (ctdl/csdl/mang/oop/hdh) or substring of subject name")
    ap.add_argument("--topk", type=int, default=8)
    ap.add_argument("--min-chars", type=int, default=200,
                    help="skip child chunks shorter than this (default 200; use 0 to disable)")
    ap.add_argument("--parent", metavar="CHILD_ID", help="print a child chunk and its parent context")
    ap.add_argument("--batch", metavar="DRAFT_JSONL", help="print candidates for every question in a draft file")
    args = ap.parse_args()

    rows = load_snapshot()
    if args.parent:
        show_parent(rows, args.parent)
    elif args.batch:
        batch(rows, args.batch, args.topk, args.min_chars)
    elif args.query:
        search(rows, args.query, resolve_subject(args.subject), args.topk, args.min_chars)
    else:
        ap.print_help()


if __name__ == "__main__":
    main()
