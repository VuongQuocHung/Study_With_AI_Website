#!/usr/bin/env python3
"""
Clean an exam-question JSON dataset and split it into:
  - labeled.json    : records with a VALID difficulty label (-> fine-tuning)
  - unlabeled.json  : records with a usable question but NO valid label (-> needs classification)
  - rejected.json   : records too broken to use (no usable question), kept for inspection

Usage:
  python clean_split.py input.json --outdir ./out
"""

import argparse
import json
import os
import re
import sys
from collections import Counter

# Canonical difficulty vocabulary. Anything that doesn't map here is treated as "no label".
DIFFICULTY_MAP = {
    "easy": "Easy", "e": "Easy", "1": "Easy", "low": "Easy", "beginner": "Easy",
    "medium": "Medium", "med": "Medium", "m": "Medium", "2": "Medium",
    "moderate": "Medium", "intermediate": "Medium",
    "hard": "Hard", "h": "Hard", "3": "Hard", "high": "Hard",
    "difficult": "Hard", "advanced": "Hard",
}

# Fields we expect; missing ones are filled with sensible defaults during cleaning.
STRING_FIELDS = ["domain", "topic", "subtopic", "question_type", "question", "answer"]
LIST_FIELDS = ["tags", "keywords", "images"]


def normalize_difficulty(value):
    """Return a canonical label ('Easy'/'Medium'/'Hard') or None if unrecognized/empty."""
    if value is None:
        return None
    key = str(value).strip().lower()
    if not key:
        return None
    return DIFFICULTY_MAP.get(key)  # None if not in the map


def clean_str(value):
    """Trim a string; treat None/empty/whitespace as None."""
    if value is None:
        return None
    s = str(value).strip()
    return s if s else None


def normalize_question_key(text):
    """A loose key for deduplication: lowercased, collapsed whitespace, no trailing punctuation."""
    if not text:
        return ""
    s = re.sub(r"\s+", " ", text.strip().lower())
    return s.strip(" .?:")

def normalize_answer_key(text):
    """A loose key for deduplication: lowercased, collapsed whitespace, no trailing punctuation."""
    if not text:
        return ""
    s = re.sub(r"\s+", " ", text.strip().lower())
    return s.strip(" .?:")

def clean_record(rec):
    """
    Return a cleaned copy of a record with:
      - trimmed string fields (empty -> None)
      - list fields guaranteed to be lists
      - canonical difficulty (or None)
    Non-dict input returns None.
    """
    if not isinstance(rec, dict):
        return None

    out = dict(rec)  # shallow copy so we don't mutate the input

    for f in STRING_FIELDS:
        out[f] = clean_str(out.get(f))

    for f in LIST_FIELDS:
        v = out.get(f)
        out[f] = v if isinstance(v, list) else []

    # source is a nested object; trim its sub-fields if present
    src = out.get("source")
    if isinstance(src, dict):
        out["source"] = {k: clean_str(v) for k, v in src.items()}
    else:
        out["source"] = {"title": None, "repo": None, "url": None}

    out["difficulty"] = normalize_difficulty(rec.get("difficulty"))
    out["requires_figure"] = bool(out.get("requires_figure", False))
    return out


def has_usable_question(rec):
    """A record is usable only if it has a non-empty question."""
    return bool(rec.get("question"))

def has_usable_answer(rec):
    """A record is usable only if it has a non-empty answer."""
    return bool(rec.get("answer"))


def main():
    parser = argparse.ArgumentParser(description="Clean and split an exam-question JSON dataset.")
    parser.add_argument("input", help="Path to the source JSON file (a list of records).")
    parser.add_argument("--outdir", default=".", help="Directory to write the output files into.")
    parser.add_argument("--keep-rejected", action="store_true",
                        help="Also write rejected.json with unusable records.")
    args = parser.parse_args()

    os.makedirs(args.outdir, exist_ok=True)

    with open(args.input, "r", encoding="utf-8") as f:
        data = json.load(f)

    if not isinstance(data, list):
        sys.exit("Error: expected the top-level JSON to be a list of records.")

    labeled, unlabeled, rejected = [], [], []
    seen_ids, seen_questions = set(), set()
    stats = Counter()
    difficulty_dist = Counter()

    for raw in data:
        stats["total"] += 1
        rec = clean_record(raw)

        if rec is None:
            stats["dropped_not_dict"] += 1
            rejected.append(raw)
            continue

        # Deduplicate by id, then by normalized question text.
        rid = rec.get("id")
        if rid is not None and rid in seen_ids:
            stats["dropped_dup_id"] += 1
            continue

        if not has_usable_question(rec):
            stats["rejected_no_question"] += 1
            rejected.append(rec)
            continue

        if not has_usable_answer(rec):
            stats["rejected_no_answer"] += 1
            rejected.append(rec)
            continue

        qkey = normalize_question_key(rec.get("question"))
        if qkey and qkey in seen_questions:
            stats["dropped_dup_question"] += 1
            continue

        if rid is not None:
            seen_ids.add(rid)
        if qkey:
            seen_questions.add(qkey)

        # Route based on whether a valid difficulty label survived normalization.
        if rec.get("difficulty") in ("Easy", "Medium", "Hard"):
            rec["label_source"] = "gold"   # human/source-provided label
            labeled.append(rec)
            difficulty_dist[rec["difficulty"]] += 1
            stats["labeled"] += 1
        else:
            rec["difficulty"] = None
            rec["label_source"] = None     # to be filled by the classifier later
            unlabeled.append(rec)
            stats["unlabeled"] += 1

    # Write outputs
    def write(name, obj):
        path = os.path.join(args.outdir, name)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(obj, fh, ensure_ascii=False, indent=2)
        return path

    write("labeled.json", labeled)
    write("unlabeled.json", unlabeled)
    if args.keep_rejected:
        write("rejected.json", rejected)

    # Report
    print("=== Cleaning report ===")
    print(f"Total input records      : {stats['total']}")
    print(f"  -> labeled             : {stats['labeled']}")
    print(f"  -> unlabeled           : {stats['unlabeled']}")
    print(f"  rejected (no question) : {stats['rejected_no_question']}")
    print(f"  rejected (no answer)   : {stats['rejected_no_answer']}")
    print(f"  dropped (not an object): {stats['dropped_not_dict']}")
    print(f"  dropped (dup id)       : {stats['dropped_dup_id']}")
    print(f"  dropped (dup question) : {stats['dropped_dup_question']}")
    print(f"Difficulty distribution  : {dict(difficulty_dist)}")


if __name__ == "__main__":
    main()
