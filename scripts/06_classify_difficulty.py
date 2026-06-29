#!/usr/bin/env python3
"""
Stage 4 — classify difficulty for unlabeled exam records via a local Ollama model.

CLI twin of 06_classify_difficulty.ipynb for headless/automated runs. run.py calls
this directly so progress streams live to the terminal — nbconvert only writes a
notebook's cell output once execution finishes, so a long classify run looks dead
silent for however long it takes. Use the notebook instead for the Kaggle GPU
bootstrap (installing Ollama, starting the server, pulling the model) or when you
want to run cell-by-cell interactively.

Usage:
    python scripts/06_classify_difficulty.py
    python scripts/06_classify_difficulty.py --model deepseek-r1:14b --k 5 --force
"""
import argparse
import json
import sys
from pathlib import Path

from tqdm import tqdm

SCRIPTS_DIR = Path(__file__).parent
ROOT = SCRIPTS_DIR.parent
sys.path.insert(0, str(ROOT / "lib"))
import classify_difficulty as cd

DEFAULT_INPUT  = ROOT / "data" / "exams" / "04_curated" / "unlabeled.json"
DEFAULT_OUTDIR = ROOT / "data" / "exams" / "05_llm_labeled"


def main() -> None:
    ap = argparse.ArgumentParser(description="Classify difficulty for unlabeled exam records.")
    ap.add_argument("--input", default=str(DEFAULT_INPUT), help="Path to unlabeled.json.")
    ap.add_argument("--outdir", default=str(DEFAULT_OUTDIR), help="Directory to write labeled_llm.json into.")
    ap.add_argument("--model", default="deepseek-r1:8b", help="Ollama model name.")
    ap.add_argument("--host", default="http://localhost:11434", help="Ollama server URL.")
    ap.add_argument("--k", type=int, default=5, help="Self-consistency samples per record.")
    ap.add_argument("--temperature", type=float, default=0.7)
    ap.add_argument("--checkpoint-every", type=int, default=5,
                     help="Write progress to disk every N newly-classified records.")
    ap.add_argument("--force", action="store_true",
                     help="Ignore any existing output and reclassify every record.")
    args = ap.parse_args()

    input_path = Path(args.input)
    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    output_path = outdir / "labeled_llm.json"

    with open(input_path, encoding="utf-8") as f:
        records = json.load(f)
    print(f"Loaded {len(records)} unlabeled records from: {input_path}")

    # Preflight: fail fast and loud if `model` isn't actually reachable/pulled, instead
    # of burning through k x N silent per-sample failures (see classify_difficulty.py —
    # self-consistency voting absorbs occasional flakiness, which would otherwise hide
    # a systemic misconfiguration like a wrong/unpulled model name).
    test = cd.classify_difficulty(
        "What is overfitting?",
        "Overfitting is when a model fits noise in the training data and fails to generalize.",
        k=1, backend="ollama", model=args.model, host=args.host, temperature=0.0,
    )
    if test["difficulty"] is None:
        sys.exit(
            f"\n✗ Preflight failed for model={args.model!r}: {test.get('_error')}\n"
            f"  Run `ollama list` to see what's pulled, then either `ollama pull {args.model}` "
            f"or pass --model with one you already have."
        )
    print(f"Preflight OK — {args.model} responded with difficulty={test['difficulty']!r}")

    # Resume: skip records already successfully classified in a prior run, retry
    # only ones that are new or that failed entirely last time (difficulty is None).
    done_by_id = {}
    if not args.force and output_path.exists():
        with open(output_path, encoding="utf-8") as f:
            for r in json.load(f):
                if r.get("difficulty") is not None:
                    done_by_id[r["id"]] = r
    todo = [r for r in records if r["id"] not in done_by_id]
    print(f"{len(done_by_id)} already classified, {len(todo)} left to classify")

    results = dict(done_by_id)

    def save_checkpoint() -> None:
        merged = [results[r["id"]] for r in records if r["id"] in results]
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(merged, f, ensure_ascii=False, indent=2)

    for i, rec in enumerate(tqdm(todo, desc="classifying"), start=1):
        result = cd.classify_difficulty(
            rec.get("question", ""), rec.get("answer", ""),
            k=args.k, backend="ollama", model=args.model, host=args.host,
            temperature=args.temperature,
        )
        merged_rec = dict(rec)
        merged_rec.update(result)
        results[rec["id"]] = merged_rec
        if i % args.checkpoint_every == 0 or i == len(todo):
            save_checkpoint()

    labeled_llm = [results[r["id"]] for r in records if r["id"] in results]
    print(f"\n{len(labeled_llm)} / {len(records)} total classified "
          f"({len(todo)} newly classified this run)")
    print(f"Saved to: {output_path}")


if __name__ == "__main__":
    main()
