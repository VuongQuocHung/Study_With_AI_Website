#!/usr/bin/env python3
"""
Stage 5 — classify difficulty for cleaned exam records.

Default backend is 'openai' (a cheap OpenAI-compatible model, gpt-4o-mini, key from
.env — no GPU); pass --backend ollama --model <name> to score with a local Ollama
model instead. The model emits a calibrated easy/medium/hard probability distribution
per question (see lib/classify_difficulty.py).

The Stage 6 confidence filter is folded in: besides labeled_llm.json (all records),
this writes confident_llm.json (difficulty_confidence ≥ --min-confidence) in the same
run. 08_filter_confident.py remains for re-thresholding without re-classifying.

run.py drives this as Stage 5; progress streams live to the terminal. With
--backend ollama you supply your own running `ollama serve` (model already pulled).

Usage:
    python scripts/pipeline/07_classify_difficulty.py
    python scripts/pipeline/07_classify_difficulty.py --model gpt-4o-mini --k 5 --force
    python scripts/pipeline/07_classify_difficulty.py --backend ollama --model deepseek-r1:8b
"""
import argparse
import json
import os
import sys
from pathlib import Path

from tqdm import tqdm

SCRIPTS_DIR = Path(__file__).parent
ROOT = SCRIPTS_DIR.parent.parent   # scripts/pipeline/ → repo root
sys.path.insert(0, str(ROOT / "lib"))
import classify_difficulty as cd
import checkpoint  # shared resume/checkpoint helper

DEFAULT_INPUT  = ROOT / "data" / "exams" / "05_curated" / "cleaned.json"
DEFAULT_OUTDIR = ROOT / "data" / "exams" / "06_llm_labeled"


def _load_dotenv(path: Path = ROOT / ".env") -> None:
    """Minimal .env loader so backend='openai' finds OPENAI_API_KEY/OPENAI_BASE_URL
    without a python-dotenv dependency. Existing env vars win (setdefault)."""
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def main() -> None:
    ap = argparse.ArgumentParser(description="Classify difficulty for cleaned exam records.")
    ap.add_argument("--input", default=str(DEFAULT_INPUT), help="Path to cleaned.json.")
    ap.add_argument("--outdir", default=str(DEFAULT_OUTDIR), help="Directory to write labeled_llm.json into.")
    ap.add_argument("--backend", choices=["openai", "ollama"], default="openai",
                     help="Classification backend. 'openai' (default) runs via an "
                          "OpenAI-compatible API (key from .env, no GPU); 'ollama' a local model.")
    ap.add_argument("--model", default=None,
                     help="Model name (default gpt-4o-mini for openai, deepseek-r1:8b for ollama).")
    ap.add_argument("--host", default="http://localhost:11434", help="Ollama server URL (backend=ollama).")
    ap.add_argument("--k", type=int, default=5, help="Self-consistency samples per record.")
    ap.add_argument("--temperature", type=float, default=0.7)
    ap.add_argument("--checkpoint-every", type=int, default=5,
                     help="Write progress to disk every N newly-classified records.")
    ap.add_argument("--min-confidence", type=float, default=0.8,
                     help="Confidence cutoff for the folded-in confident_llm.json (default: 0.8).")
    ap.add_argument("--keep-rejected", action="store_true",
                     help="Also write low_confidence_llm.json (records below the cutoff).")
    ap.add_argument("--force", action="store_true",
                     help="Ignore any existing output and reclassify every record.")
    ap.add_argument("--resume", action="store_true",
                     help="Resume from labeled_llm.json without prompting.")
    ap.add_argument("--restart", action="store_true",
                     help="Discard labeled_llm.json and reclassify every record.")
    args = ap.parse_args()

    model = args.model or ("gpt-4o-mini" if args.backend == "openai" else "deepseek-r1:8b")
    if args.backend == "openai":
        _load_dotenv()
        if not os.environ.get("OPENAI_API_KEY"):
            sys.exit("\n✗ backend 'openai' needs OPENAI_API_KEY — put it in .env or the environment.")

    input_path = Path(args.input)
    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    output_path = outdir / "labeled_llm.json"

    with open(input_path, encoding="utf-8") as f:
        records = json.load(f)
    print(f"Loaded {len(records)} cleaned records from: {input_path}")

    # Preflight: fail fast and loud if `model` isn't actually reachable, instead of
    # burning through k x N silent per-sample failures (see classify_difficulty.py —
    # averaging absorbs occasional flakiness, which would otherwise hide a systemic
    # misconfiguration like a wrong model name or a bad API key).
    test = cd.classify_difficulty(
        "What is overfitting?",
        "Overfitting is when a model fits noise in the training data and fails to generalize.",
        k=1, backend=args.backend, model=model, host=args.host, temperature=0.0,
    )
    if test["difficulty"] is None:
        hint = (f"  Run `ollama list` to see what's pulled, then `ollama pull {model}` "
                f"or pass --model with one you already have."
                if args.backend == "ollama" else
                "  Check OPENAI_API_KEY in .env, the --model name, and network access.")
        sys.exit(f"\n✗ Preflight failed for backend={args.backend!r} model={model!r}: "
                 f"{test.get('_error')}\n{hint}")
    print(f"Preflight OK — {model} responded with difficulty={test['difficulty']!r}")

    # Resume: skip records already successfully classified in a prior run, retry
    # only ones that are new or that failed entirely last time (difficulty is None).
    # The output file itself is the checkpoint; the shared helper prompts resume-vs-
    # restart (or honours --resume/--restart/--force, or auto-resumes when non-TTY).
    resume = checkpoint.resume_decision(
        output_path, resume=args.resume, restart=args.restart, force=args.force,
        stage="5 — Classify difficulty")
    done_by_id = {}
    if resume and output_path.exists():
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
            k=args.k, backend=args.backend, model=model, host=args.host,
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

    # Fold the Stage 6 confidence filter into this run: write the confident subset
    # alongside labeled_llm.json so one pass yields the trustworthy labels. 08_filter_
    # confident.py stays available to re-threshold without re-running the classifier.
    confident, low = cd.split_by_confidence(labeled_llm, args.min_confidence)
    conf_path = outdir / "confident_llm.json"
    with open(conf_path, "w", encoding="utf-8") as f:
        json.dump(confident, f, ensure_ascii=False, indent=2)
    print(f"Confident (difficulty_confidence ≥ {args.min_confidence}): "
          f"{len(confident)}/{len(labeled_llm)} → {conf_path}")
    if args.keep_rejected:
        low_path = outdir / "low_confidence_llm.json"
        with open(low_path, "w", encoding="utf-8") as f:
            json.dump(low, f, ensure_ascii=False, indent=2)
        print(f"Low-confidence (< {args.min_confidence}): {len(low)} → {low_path}")


if __name__ == "__main__":
    main()
