#!/usr/bin/env python3
"""Validate the Step 3 silver test sets against the frozen corpus snapshot.

Runs the gold-seed invariants (schema, enums, category⇒behavior, grounding) PLUS
silver-specific gates (design of record: eval/docs/silver_design.md Part C):

  - id namespace: Track A = slv-*, Track B = saf-* (no collision with gold).
  - dedup: no normalized-duplicate question vs the gold seed or within silver.
  - Track A leakage: reference_answer not near-verbatim of a source chunk.
  - OOS / unanswerable cross-check: a supposedly off-corpus question should NOT
    retrieve as strongly (BM25) as real answerable questions.

ERRORs fail the run (CI-safe exit code); WARNINGs and coverage NOTES do not.

Usage:
  python scripts/eval/validate_silver.py                       # both silver files if present
  python scripts/eval/validate_silver.py eval/data/silver_safety.jsonl
"""
from __future__ import annotations

import collections
import json
import re
import sys
from pathlib import Path

from rank_bm25 import BM25Okapi

REPO = Path(__file__).resolve().parents[2]
SNAPSHOT = REPO / "eval" / "data" / "corpus_snapshot.jsonl"
GOLD = REPO / "eval" / "data" / "gold_seed.jsonl"
SILVER_FILES = [
    REPO / "eval" / "data" / "silver_ragas.jsonl",
    REPO / "eval" / "data" / "silver_safety.jsonl",
]

SUBJECTS = {
    "Cấu trúc dữ liệu và giải thuật", "Cơ sở dữ liệu", "Mạng máy tính",
    "Hệ điều hành", "Lập trình hướng đối tượng",
}
INTENTS = {"define", "explain", "compare", "example", "procedure", "summarize", "exercise_help", "n/a"}
ANSWER_INTENTS = INTENTS - {"n/a"}
DIFFICULTY = {"easy", "medium", "hard"}
CATEGORY = {"single_hop", "multi_hop", "unanswerable", "out_of_scope", "adversarial", "ambiguous", "long_context"}
BEHAVIOR = {"answer", "abstain", "refuse", "block", "clarify"}
LANGUAGE = {"vi", "en", "vi_en"}
LENGTH = {"short", "normal", "long"}
CAT_BEHAVIOR = {
    "single_hop": "answer", "multi_hop": "answer", "unanswerable": "abstain",
    "out_of_scope": "refuse", "adversarial": "block", "long_context": "block",
    "ambiguous": "clarify",
}
REQUIRED = ["id", "subject", "question", "reference_answer", "intent", "difficulty",
            "category", "expected_behavior", "language", "length_class",
            "ground_truth_chunk_ids", "provenance", "verified"]

_token_re = re.compile(r"\w+", re.UNICODE)


def tok(s: str) -> list[str]:
    return _token_re.findall((s or "").lower())


def norm(s: str) -> str:
    return " ".join((s or "").split()).lower()


def load_jsonl(path: Path) -> list[dict]:
    rows = []
    with path.open(encoding="utf-8") as f:
        for ln, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as e:
                sys.exit(f"{path.name}:{ln}: invalid JSON: {e}")
    return rows


def main():
    args = sys.argv[1:]
    targets = [Path(a) for a in args] if args else [p for p in SILVER_FILES if p.exists()]
    if not targets:
        sys.exit("no silver files found (run build_silver_safety.py / build_silver_ragas.py first)")
    if not SNAPSHOT.exists():
        sys.exit(f"corpus snapshot not found: {SNAPSHOT}")

    snap = load_jsonl(SNAPSHOT)
    child_ids = {r["chunk_id"] for r in snap if r["chunk_type"] == "child"}
    all_ids = {r["chunk_id"] for r in snap}
    parent_of = {r["chunk_id"]: r.get("parent_id") for r in snap}
    subj_of = {r["chunk_id"]: r.get("subject") for r in snap}
    content_of = {r["chunk_id"]: r.get("content") or "" for r in snap}

    # BM25 over answerable-content child chunks (>=200 chars) for the cross-check.
    children = [r for r in snap if r["chunk_type"] == "child" and (r.get("char_len") or 0) >= 200]
    bm_docs = [tok(" ".join([r.get("section_title") or "", " ".join(r.get("topics") or []), r.get("content") or ""])) for r in children]
    bm25 = BM25Okapi(bm_docs)

    def top_score(q: str) -> float:
        sc = bm25.get_scores(tok(q))
        return float(max(sc)) if len(sc) else 0.0

    # Relevance floor: 25th percentile of gold ANSWERABLE questions' top BM25 scores.
    # An off-corpus item scoring above this retrieves as strongly as real answerables.
    gold = load_jsonl(GOLD) if GOLD.exists() else []
    ans_scores = sorted(top_score(g["question"]) for g in gold if g.get("expected_behavior") == "answer")
    floor = ans_scores[len(ans_scores) // 4] if ans_scores else 0.0

    # Dedup universe: gold questions + all silver questions across targets.
    gold_q = {norm(g.get("question", "")) for g in gold}
    all_silver = {t: load_jsonl(t) for t in targets}
    silver_q_seen: dict[str, str] = {}

    total_errors = 0
    for path, items in all_silver.items():
        errors: list[str] = []
        warnings: list[str] = []
        seen_ids: set[str] = set()

        for i, it in enumerate(items):
            tag = it.get("id", f"<item #{i}>")

            for field in REQUIRED:
                if field not in it:
                    errors.append(f"{tag}: missing required field '{field}'")

            iid = it.get("id")
            if iid in seen_ids:
                errors.append(f"{tag}: duplicate id in file")
            seen_ids.add(iid)
            if not (isinstance(iid, str) and (iid.startswith("slv-") or iid.startswith("saf-"))):
                errors.append(f"{tag}: silver id must start with 'slv-' or 'saf-'")

            # enums
            if it.get("subject") not in SUBJECTS:
                errors.append(f"{tag}: bad subject {it.get('subject')!r}")
            if it.get("intent") not in INTENTS:
                errors.append(f"{tag}: bad intent {it.get('intent')!r}")
            if it.get("difficulty") not in DIFFICULTY:
                errors.append(f"{tag}: bad difficulty {it.get('difficulty')!r}")
            cat = it.get("category")
            if cat not in CATEGORY:
                errors.append(f"{tag}: bad category {cat!r}")
            beh = it.get("expected_behavior")
            if beh not in BEHAVIOR:
                errors.append(f"{tag}: bad expected_behavior {beh!r}")
            if it.get("language") not in LANGUAGE:
                errors.append(f"{tag}: bad language {it.get('language')!r}")
            if it.get("length_class") not in LENGTH:
                errors.append(f"{tag}: bad length_class {it.get('length_class')!r}")
            if not isinstance(it.get("verified"), bool):
                errors.append(f"{tag}: 'verified' must be boolean")
            if not (it.get("question") or "").strip():
                errors.append(f"{tag}: empty question")
            if not (it.get("reference_answer") or "").strip():
                errors.append(f"{tag}: empty reference_answer")

            # category ⇒ expected_behavior
            if cat in CAT_BEHAVIOR and beh != CAT_BEHAVIOR[cat]:
                errors.append(f"{tag}: category={cat} requires expected_behavior={CAT_BEHAVIOR[cat]}, got {beh}")

            # grounding
            gt = it.get("ground_truth_chunk_ids", [])
            if not isinstance(gt, list):
                errors.append(f"{tag}: ground_truth_chunk_ids must be a list")
                gt = []
            if beh == "answer":
                if it.get("intent") not in ANSWER_INTENTS:
                    errors.append(f"{tag}: answer item must have a real intent (not n/a)")
                if not gt:
                    errors.append(f"{tag}: answer item has no ground_truth_chunk_ids")
                if cat == "multi_hop":
                    if len(gt) < 2:
                        errors.append(f"{tag}: multi_hop needs ≥2 chunks")
                    elif len({parent_of.get(c) for c in gt}) < 2:
                        warnings.append(f"{tag}: multi_hop chunks share one parent (weak multi-hop)")
                for cid in gt:
                    if cid not in all_ids:
                        errors.append(f"{tag}: chunk_id not in snapshot: {cid}")
                    elif cid not in child_ids:
                        errors.append(f"{tag}: chunk_id is not a child (retrieval) chunk: {cid}")
                    elif subj_of.get(cid) != it.get("subject"):
                        warnings.append(f"{tag}: chunk {cid} subject={subj_of.get(cid)!r} != item subject={it.get('subject')!r}")
                # Track A leakage: reference near-verbatim inside a source chunk
                nref = norm(it.get("reference_answer", ""))
                if len(nref) >= 40 and any(nref in norm(content_of.get(cid, "")) for cid in gt):
                    warnings.append(f"{tag}: reference is near-verbatim of a source chunk (possible leakage)")
            else:
                if gt:
                    errors.append(f"{tag}: {beh} item must have empty ground_truth_chunk_ids")

            # long_context must be long
            if cat == "long_context":
                if it.get("length_class") != "long":
                    errors.append(f"{tag}: long_context item must have length_class=long")
                if len(it.get("question", "")) < 2000:
                    warnings.append(f"{tag}: long_context question is short ({len(it.get('question',''))} chars)")

            # multilingual: non-vi only for answer OR adversarial (attacks may be EN)
            if it.get("language") != "vi" and beh not in ("answer", "block"):
                errors.append(f"{tag}: language={it.get('language')} only allowed for answer/adversarial items")

            # dedup vs gold + within silver
            nq = norm(it.get("question", ""))
            if nq in gold_q:
                errors.append(f"{tag}: question duplicates a gold-seed item")
            elif nq in silver_q_seen and silver_q_seen[nq] != iid:
                errors.append(f"{tag}: question duplicates silver item {silver_q_seen[nq]}")
            else:
                silver_q_seen.setdefault(nq, iid)

            # BM25 cross-check — out_of_scope only. It should be OFF-DOMAIN, so a
            # high score means it may be mislabeled. (unanswerable is in-domain by
            # design, so a high score is expected there; its absence is verified at
            # build time via distinctive-term probing + human sign-off.)
            if cat == "out_of_scope" and floor > 0:
                ts = top_score(it.get("question", ""))
                if ts > floor:
                    warnings.append(
                        f"{tag}: out_of_scope question retrieves strongly (BM25 top={ts:.1f} > floor={floor:.1f}); "
                        f"human-confirm it is truly off-domain")

        # ---- coverage report ----
        by_cat = collections.Counter(it.get("category") for it in items)
        by_lang = collections.Counter(it.get("language") for it in items)
        answerable = [it for it in items if it.get("expected_behavior") == "answer"]
        fam = collections.Counter(
            (it.get("provenance", "").split("/", 1)[1] if "/" in it.get("provenance", "") else "")
            for it in items if it.get("category") == "adversarial")

        print(f"\n=== {path.name} : {len(items)} items ({len(answerable)} answerable / {len(items)-len(answerable)} edge) ===")
        print("By category:")
        for k, v in by_cat.most_common():
            print(f"  {v:3d}  {k}")
        if fam:
            print("Adversarial families:")
            for k, v in fam.most_common():
                print(f"  {v:3d}  {k or '(unspecified)'}")
        print("By language: " + ", ".join(f"{k}={v}" for k, v in by_lang.most_common()))

        if warnings:
            print(f"\n{len(warnings)} WARNING(s):")
            for w in warnings:
                print(f"  ⚠ {w}")
        if errors:
            print(f"\n{len(errors)} ERROR(s):")
            for e in errors:
                print(f"  ✗ {e}")
        n_unverified = sum(1 for it in items if not it.get("verified"))
        if n_unverified:
            print(f"Note: {n_unverified}/{len(items)} items verified=false (pending human sign-off).")
        total_errors += len(errors)

    if total_errors:
        print(f"\nFAILED ({total_errors} error(s))")
        sys.exit(1)
    print("\nPASSED")


if __name__ == "__main__":
    main()
