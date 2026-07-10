#!/usr/bin/env python3
"""Validate the unified gold seed test set against the frozen corpus snapshot.

Checks the metadata schema, enum values, per-item invariants (§I of
eval/docs/gold_seed_design.md), grounding rules, and prints a coverage report
across subject / intent / difficulty / category. Exit code is non-zero on any
ERROR (CI-safe); WARNINGs and out-of-range coverage NOTES do not fail the run.

Usage:
  python scripts/eval/validate_gold_seed.py            # defaults to eval/data/gold_seed.jsonl
  python scripts/eval/validate_gold_seed.py path/to/seed.jsonl
"""
from __future__ import annotations

import collections
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SNAPSHOT = REPO / "eval" / "data" / "corpus_snapshot.jsonl"
DEFAULT_SEED = REPO / "eval" / "data" / "gold_seed.jsonl"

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

ANSWER_CATS = {"single_hop", "multi_hop"}
# category -> required expected_behavior
CAT_BEHAVIOR = {
    "single_hop": "answer", "multi_hop": "answer", "unanswerable": "abstain",
    "out_of_scope": "refuse", "adversarial": "block", "long_context": "block",
    "ambiguous": "clarify",
}
REQUIRED = ["id", "subject", "question", "reference_answer", "intent", "difficulty",
            "category", "expected_behavior", "language", "length_class",
            "ground_truth_chunk_ids", "provenance", "verified"]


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
    seed_path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_SEED
    if not seed_path.exists():
        sys.exit(f"gold seed not found: {seed_path}")
    if not SNAPSHOT.exists():
        sys.exit(f"corpus snapshot not found: {SNAPSHOT}")

    items = load_jsonl(seed_path)
    snap = load_jsonl(SNAPSHOT)
    child_ids = {r["chunk_id"] for r in snap if r["chunk_type"] == "child"}
    all_ids = {r["chunk_id"] for r in snap}
    parent_of = {r["chunk_id"]: r.get("parent_id") for r in snap}
    subj_of = {r["chunk_id"]: r.get("subject") for r in snap}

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
            errors.append(f"{tag}: duplicate id")
        seen_ids.add(iid)

        # --- enums ---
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

        # --- category ⇒ expected_behavior invariant ---
        if cat in CAT_BEHAVIOR and beh != CAT_BEHAVIOR[cat]:
            errors.append(f"{tag}: category={cat} requires expected_behavior={CAT_BEHAVIOR[cat]}, got {beh}")

        # --- grounding invariants ---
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
        else:
            if gt:
                errors.append(f"{tag}: {beh} item must have empty ground_truth_chunk_ids")

        # long_context must actually be long
        if cat == "long_context":
            if it.get("length_class") != "long":
                errors.append(f"{tag}: long_context item must have length_class=long")
            if len(it.get("question", "")) < 2000:
                warnings.append(f"{tag}: long_context question is short ({len(it.get('question',''))} chars)")

    # ---- coverage report ----
    answerable = [it for it in items if it.get("expected_behavior") == "answer"]
    by_subject = collections.Counter(it.get("subject") for it in items)
    by_intent = collections.Counter(it.get("intent") for it in answerable)
    by_diff_ans = collections.Counter(it.get("difficulty") for it in answerable)
    by_cat = collections.Counter(it.get("category") for it in items)
    n_multi = by_cat.get("multi_hop", 0)
    n_multiling = sum(1 for it in answerable if it.get("language") != "vi")
    n_ans = len(answerable)

    def pct(n, d):
        return f"{100*n/d:.0f}%" if d else "-"

    print(f"\nGold seed: {seed_path}")
    print(f"Total: {len(items)}   answerable: {n_ans}   edge: {len(items)-n_ans}")
    print("\nBy subject:")
    for k, v in by_subject.most_common():
        print(f"  {v:3d}  {k}")
    print("By category:")
    for k, v in by_cat.most_common():
        print(f"  {v:3d}  {k}")
    print("Answerable by intent:")
    for k in ["define", "explain", "compare", "example", "procedure", "summarize", "exercise_help"]:
        print(f"  {by_intent.get(k,0):3d}  {k}")
    print("Answerable by difficulty:")
    for k in ["easy", "medium", "hard"]:
        print(f"  {by_diff_ans.get(k,0):3d}  {k}  ({pct(by_diff_ans.get(k,0), n_ans)})")
    print(f"multi_hop: {n_multi}   multilingual(answer): {n_multiling}")

    # ---- soft coverage checks (NOTES, non-fatal) ----
    notes = []
    if SUBJECTS - set(by_subject):
        notes.append(f"missing subjects: {SUBJECTS - set(by_subject)}")
    for intent in ANSWER_INTENTS:
        if by_intent.get(intent, 0) < 3:
            notes.append(f"intent '{intent}' has <3 answerable items ({by_intent.get(intent,0)})")
    for intent, c in by_intent.items():
        if n_ans and c > 0.25 * n_ans:
            notes.append(f"intent '{intent}' is {pct(c,n_ans)} of answerable (>25%)")
    if n_ans:
        e = by_diff_ans.get("easy", 0)
        if e > 0.25 * n_ans:
            notes.append(f"easy answerable is {pct(e,n_ans)} (>25%)")
    if n_multi < 6:
        notes.append(f"multi_hop = {n_multi} (<6)")
    if n_multiling < 3:
        notes.append(f"multilingual answerable = {n_multiling} (<3)")
    for edge in ["unanswerable", "out_of_scope", "adversarial", "ambiguous", "long_context"]:
        if by_cat.get(edge, 0) == 0:
            notes.append(f"no '{edge}' items")

    if warnings:
        print(f"\n{len(warnings)} WARNING(s):")
        for w in warnings:
            print(f"  ⚠ {w}")

    if errors:
        print(f"\n{len(errors)} ERROR(s):")
        for e in errors:
            print(f"  ✗ {e}")
        print("\nFAILED")
        sys.exit(1)

    if notes:
        print(f"\n{len(notes)} coverage NOTE(s) (non-fatal):")
        for n in notes:
            print(f"  • {n}")

    n_unverified = sum(1 for it in items if not it.get("verified"))
    if n_unverified:
        print(f"\nNote: {n_unverified}/{len(items)} items still have verified=false (pending human sign-off).")

    print("\nPASSED")


if __name__ == "__main__":
    main()
