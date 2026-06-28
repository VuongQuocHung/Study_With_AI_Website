#!/usr/bin/env python3
"""
Filter Stage 5's LLM-classified records down to ones the model was consistently
sure about, so only those are safe to treat as a label for fine-tuning.

Stage 5 (07_classify_difficulty.py) stamps each record with `difficulty_confidence`
— the self-consistency vote-share out of k samples. Not every classification clears
a bar worth trusting; this stage applies a cutoff and keeps only the records that do.

Usage:
  python 08_filter_confident.py labeled_llm.json --outdir ./out
  python 08_filter_confident.py labeled_llm.json --outdir ./out --min-confidence 0.6 --keep-rejected
"""

import argparse
import json
import os
import sys
from collections import Counter


def main():
    parser = argparse.ArgumentParser(
        description="Keep only LLM-classified records above a confidence cutoff.")
    parser.add_argument("input", help="Path to labeled_llm.json (Stage 4 output).")
    parser.add_argument("--outdir", default=".", help="Directory to write the output files into.")
    parser.add_argument("--min-confidence", type=float, default=0.8,
                         help="Minimum difficulty_confidence to keep a record (default: 0.8).")
    parser.add_argument("--keep-rejected", action="store_true",
                         help="Also write low_confidence_llm.json with the records that didn't clear the cutoff.")
    args = parser.parse_args()

    os.makedirs(args.outdir, exist_ok=True)

    with open(args.input, "r", encoding="utf-8") as f:
        data = json.load(f)

    if not isinstance(data, list):
        sys.exit("Error: expected the top-level JSON to be a list of records.")

    confident, low_confidence = [], []
    stats = Counter()
    difficulty_dist = Counter()

    for rec in data:
        stats["total"] += 1
        conf = rec.get("difficulty_confidence")
        if conf is not None and conf >= args.min_confidence:
            confident.append(rec)
            difficulty_dist[rec.get("difficulty")] += 1
            stats["kept"] += 1
        else:
            low_confidence.append(rec)
            stats["below_cutoff"] += 1

    def write(name, obj):
        path = os.path.join(args.outdir, name)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(obj, fh, ensure_ascii=False, indent=2)
        return path

    write("confident_llm.json", confident)
    if args.keep_rejected:
        write("low_confidence_llm.json", low_confidence)

    print("=== Confidence filter report ===")
    print(f"Input records             : {stats['total']}")
    print(f"  -> kept (>= {args.min_confidence})   : {stats['kept']}")
    print(f"  -> below cutoff          : {stats['below_cutoff']}")
    print(f"Difficulty distribution (kept): {dict(difficulty_dist)}")


if __name__ == "__main__":
    main()
