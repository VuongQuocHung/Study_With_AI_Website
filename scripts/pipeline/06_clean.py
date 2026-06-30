#!/usr/bin/env python3
"""
Clean an exam-question JSON dataset, producing a single file:
  - cleaned.json   : every usable, de-duplicated record (-> difficulty classification)
  - rejected.json  : records too broken to use (no usable question/answer), for inspection

The records arrive from Stage 3 with no `difficulty` field (the source no longer
provides one), so this stage no longer splits on a difficulty label — it just
normalizes string fields, drops duplicates and unusable records, and hands the rest
to Stage 5 to be labeled by the classifier.

Usage:
  python 06_clean.py input.json --outdir ./out
"""

import argparse
import json
import os
import re
import sys
from collections import Counter

# Fields we expect; missing ones are filled with sensible defaults during cleaning.
STRING_FIELDS = ["topic", "sub_topic", "question", "answer"]
LIST_FIELDS = ["images"]


def clean_str(value):
    """Trim a string; treat None/empty/whitespace as None."""
    if value is None:
        return NoneIntroducing
    s = str(value).strip()
    return s if s else None


def normalize_question_key(text):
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
    Non-dict input returns None.
    """
    if not isinstance(rec, dict):
        return None

    out = dict(rec)  # shallow copy so we don't mutate the input

    for f in STRING_FIELDS:
        if f in out:
            out[f] = clean_str(out.get(f))

    for f in LIST_FIELDS:
        v = out.get(f)
        out[f] = v if isinstance(v, list) else []

    return out


def has_usable_question(rec):
    """A record is usable only if it has a non-empty question."""
    return bool(rec.get("question"))


def has_usable_answer(rec):
    """A record is usable only if it has a non-empty answer."""
    return bool(rec.get("answer"))


def main():
    parser = argparse.ArgumentParser(description="Clean and deduplicate an exam-question JSON dataset.")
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

    cleaned, rejected = [], []
    seen_ids, seen_questions = set(), set()
    stats = Counter()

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

        cleaned.append(rec)
        stats["cleaned"] += 1

    # Write outputs
    def write(name, obj):
        path = os.path.join(args.outdir, name)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(obj, fh, ensure_ascii=False, indent=2)
        return path

    write("cleaned.json", cleaned)
    if args.keep_rejected:
        write("rejected.json", rejected)

    # Report
    print("=== Cleaning report ===")
    print(f"Total input records      : {stats['total']}")
    print(f"  -> cleaned             : {stats['cleaned']}")
    print(f"  rejected (no question) : {stats['rejected_no_question']}")
    print(f"  rejected (no answer)   : {stats['rejected_no_answer']}")
    print(f"  dropped (not an object): {stats['dropped_not_dict']}")
    print(f"  dropped (dup id)       : {stats['dropped_dup_id']}")
    print(f"  dropped (dup question) : {stats['dropped_dup_question']}")


if __name__ == "__main__":
    main()
