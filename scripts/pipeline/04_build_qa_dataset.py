"""Stage 2 — Build the Q&A dataset (local, no GPU).

Routes each `.md` file under the standardized folder to the right adapter
(Stanford-style exam / GitHub Q&A / LLM fallback) via `lib/qa_ingest.py` and
writes one flat JSON list in the curated output schema:

    id, uid, source_origin{institution, course, exam}, topic, sub_topic,
    question_format, points, question, answer, images[...]

Extraction runs against a cheap, fast OpenAI model by default (key from `.env`,
no GPU). `--backend ollama` still works for a local model if you have `ollama
serve` running.

`run.py` drives this as Stage 2; this script is the standalone twin for quick
iteration / inspection (prints a summary and a couple of sample records).

Usage:
    python scripts/pipeline/04_build_qa_dataset.py
    python scripts/pipeline/04_build_qa_dataset.py --model gpt-4.1-mini
    python scripts/pipeline/04_build_qa_dataset.py --input-dir mock_data/02_standardized --no-save
"""

import argparse
import json
import os
import sys
from collections import Counter
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
ROOT = SCRIPTS_DIR.parent.parent   # scripts/pipeline/ → repo root
sys.path.insert(0, str(ROOT / "lib"))
import qa_ingest  # noqa: E402

DEFAULT_INPUT  = ROOT / "data" / "exams" / "02_standardized"
DEFAULT_OUTPUT = ROOT / "data" / "exams" / "03_aggregated" / "dataset_qa_all.json"


def _load_dotenv(path: Path = ROOT / ".env") -> None:
    """Minimal .env loader so backend='openai' finds OPENAI_API_KEY/OPENAI_BASE_URL."""
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def main() -> None:
    ap = argparse.ArgumentParser(description="Build the Stage 2 Q&A dataset locally.")
    ap.add_argument("--input-dir", type=Path, default=DEFAULT_INPUT,
                    help=f"Folder of standardized .md files (default: {DEFAULT_INPUT}).")
    ap.add_argument("--output", type=Path, default=DEFAULT_OUTPUT,
                    help=f"Where to write the aggregated JSON (default: {DEFAULT_OUTPUT}).")
    ap.add_argument("--backend", choices=["openai", "ollama"], default="openai",
                    help="Extraction backend for the LLM-fallback adapter (default: openai).")
    ap.add_argument("--model", default=None,
                    help="Model name (default gpt-4o-mini for openai, deepseek-r1:8b for ollama).")
    ap.add_argument("--ollama-host", default="http://localhost:11434",
                    help="Ollama server URL (when --backend ollama).")
    ap.add_argument("--no-save", action="store_true",
                    help="Run and summarise but don't write the JSON file.")
    args = ap.parse_args()

    model = args.model or ("gpt-4o-mini" if args.backend == "openai" else "deepseek-r1:8b")

    _load_dotenv()
    if args.backend == "openai" and not os.environ.get("OPENAI_API_KEY"):
        sys.exit("✗ backend 'openai' needs OPENAI_API_KEY — put it in .env or the environment.")

    if not args.input_dir.exists():
        sys.exit(f"✗ Input folder not found: {args.input_dir}")

    print(f"Scanning: {args.input_dir}   backend={args.backend}  model={model}")
    records = qa_ingest.ingest_dir(
        str(args.input_dir), backend=args.backend, model=model,
        host=args.ollama_host, verbose=True)

    # Quick look — Stage 2 is extraction only; difficulty is added later by Stage 4.
    print("\nby course      :", dict(Counter(r["source_origin"].get("course") for r in records)))
    print("by format      :", dict(Counter(r["question_format"] for r in records)))
    print("with answer    :", sum(bool(r["answer"]) for r in records))
    print("with points    :", sum(r["points"] is not None for r in records))
    print("empty (to clean):", sum(not r["answer"] for r in records))
    for r in records[:2]:
        print("\n" + json.dumps(r, ensure_ascii=False, indent=2)[:700], "\n---")

    if args.no_save:
        print(f"\n(--no-save) {len(records)} records held in memory, not written.")
        return

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, indent=2)
    print(f"\n✓ Saved {len(records)} records → {args.output}")


if __name__ == "__main__":
    main()
