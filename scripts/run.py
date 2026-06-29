"""Pipeline runner — one command for the whole PDF/MD → curated dataset flow.

Stage 0 (optional, either dataset) discovers and downloads source PDFs:

    Stage 0     00_scrape_mit_ocw.py
                Search MIT OCW → data/{documents,exams}/01_raw/<course_slug>/
                (routes each course section to documents or exams by keyword)

Two dataset modes are supported:

    documents   Runs scripts 01–03 only (pdf → md → postprocess → images).
                Source:  data/documents/01_raw
                Output:  data/documents/02_standardized

    exams       Full six-stage pipeline.
                Stage 1  01_pdf_to_md.py + 02_postprocess_md.py + 03_download_images.py
                         01_raw → 02_standardized
                Stage 2  Q&A extraction (lib/qa_ingest.py)
                         02_standardized → 03_aggregated
                         Runs locally via a cheap OpenAI model (default
                         'openai', no GPU); 'ollama' for a local model.
                         question_format is chosen from a FIXED list with a
                         per-format probability; writes dataset_qa_all.json (full,
                         feeds Stage 3) plus two side files split on
                         question_format_confidence at --min-confidence (0.8).
                Stage 3  05_normalize_topics.py
                         03_aggregated → 04_normalized
                         Maps free-form topic/sub_topic onto a curated taxonomy
                         via an LLM (same backend contract as Stage 2); attaches a
                         labeling probability and splits on --min-confidence (0.8)
                         into a confident file + a low-confidence review file.
                Stage 4  06_clean.py
                         04_normalized → 05_curated
                         Cleans/deduplicates into a single cleaned.json (no label
                         split — records have no source difficulty).
                Stage 5  07_classify_difficulty.py
                         05_curated (cleaned.json) → 06_llm_labeled
                         Default backend 'openai' (gpt-4o-mini, key from .env, no GPU);
                         emits a calibrated easy/medium/hard probability per question.
                         'ollama' for a local model. The confidence filter is folded in:
                         writes labeled_llm.json (all) AND confident_llm.json
                         (difficulty_confidence ≥ --min-confidence) in the same run.
                Stage 6  08_filter_confident.py
                         06_llm_labeled → 07_confident
                         Standalone re-threshold of Stage 5's labels (no LLM) — use it
                         to re-filter at a new --min-confidence without re-classifying.

Usage:
    python scripts/run.py                          # interactive dataset + folder/stage picker
    python scripts/run.py --dataset documents      # documents mode, skips dataset menu
    python scripts/run.py --dataset exams          # exams mode, skips dataset menu
    python scripts/run.py --dataset exams --stages 1 --folder deep_learning --llm ollama --force
    python scripts/run.py --dataset exams --data-root mock_data --stages 2 3 4 5 6
    python scripts/run.py --scrape --keyword "deep learning" --dataset exams --stages 1

Common flags:
    --dataset {documents,exams}   which dataset to process (skips the dataset menu)
    --data-root DIR         override the dataset root (default data/<dataset>/); stage
                            subfolders become DIR/01_raw, 02_standardized, … (e.g. mock_data)
    --stages N [N ...]      exams only: stages to run (1, 2, 3, 4, 5, 6, or "all")
    --scrape                stage 0: search & download MIT OCW PDFs before processing (either dataset)
    --keyword KEYWORD       stage 0: MIT OCW search keyword or course URL (skips the prompt; implies --scrape)
    --folder NAME           stage 1: process this subfolder only (skips folder menu)
    --all                   stage 1: process all subfolders
    --force                 re-do existing outputs / re-download images / re-download PDFs (stage 0)
    --llm {gemini,ollama,openai,none}   stage 1: LLM backend for math repair
    --ollama-model MODEL    stage 1: Ollama model (when --llm ollama)
    --openai-base-url URL   stage 1: base URL of OpenAI-compatible server (when --llm openai)
    --openai-model MODEL    stage 1: model name for that server (when --llm openai)
    --no-diagrams           stage 1: skip the PyMuPDF figure crop
    --no-images             stage 1: skip the remote-image download
    --no-zip                stage 1: don't build the intermediate zip
    --stage2-backend {openai,ollama}  stage 2: extraction backend (default: openai, local/no-GPU)
    --stage2-model MODEL    stage 2: model name (default gpt-4o-mini for openai)
    --stage3-backend {openai,ollama}  stage 3: topic-normalization backend (default: openai)
    --stage3-model MODEL    stage 3: model name (default gpt-4o-mini for openai)
    --stage5-backend {openai,ollama}  stage 5: difficulty-classification backend (default: openai)
    --stage5-model MODEL    stage 5: model name (default gpt-4o-mini for openai)
    --keep-rejected         stage 4 & 6 (exams): also write the discarded records
    --min-confidence FLOAT  stage 2, 3, 5 & 6: confidence cutoff (default: 0.8) — stage 2 splits on
                            question_format_confidence; stage 3 splits on label_confidence;
                            stage 5 (folded-in filter) & stage 6 split on difficulty_confidence
"""

import argparse
import json
import os
import subprocess
import sys
import zipfile
from pathlib import Path

SCRIPTS_DIR = Path(__file__).parent
ROOT = SCRIPTS_DIR.parent

# ---------------------------------------------------------------------------
# Per-dataset directory roots  (resolved after the user picks a dataset)
# ---------------------------------------------------------------------------

# Exams dataset — lives under data/exams/
_EXAMS_ROOT      = ROOT / "data" / "exams"
_EXAMS_RAW       = _EXAMS_ROOT / "01_raw"
_EXAMS_PROCESSED = _EXAMS_ROOT / "02_standardized"
_EXAMS_AGGR      = _EXAMS_ROOT / "03_aggregated"
_EXAMS_NORMALIZED  = _EXAMS_ROOT / "04_normalized"
_EXAMS_CURATED   = _EXAMS_ROOT / "05_curated"
_EXAMS_LLM_LABELED = _EXAMS_ROOT / "06_llm_labeled"
_EXAMS_CONFIDENT   = _EXAMS_ROOT / "07_confident"

# Documents dataset — lives under data/documents/
_DOCS_ROOT       = ROOT / "data" / "documents"
_DOCS_RAW        = _DOCS_ROOT / "01_raw"
_DOCS_PROCESSED  = _DOCS_ROOT / "02_standardized"

# These are set dynamically in main() once the user picks a dataset.
RAW_DIR        = _EXAMS_RAW
PROCESSED_DIR  = _EXAMS_PROCESSED
AGGREGATED_DIR = _EXAMS_AGGR
NORMALIZED_DIR = _EXAMS_NORMALIZED
CURATED_DIR    = _EXAMS_CURATED
LLM_LABELED_DIR = _EXAMS_LLM_LABELED
CONFIDENT_DIR   = _EXAMS_CONFIDENT

# Stage 0 (optional, either dataset — routes downloads by section keyword)
_S0_SCRAPE = SCRIPTS_DIR / "00_scrape_mit_ocw.py"

# Stage 1 sub-scripts (run in order)
_S1_PDF    = SCRIPTS_DIR / "01_pdf_to_md.py"
_S1_POST   = SCRIPTS_DIR / "02_postprocess_md.py"
_S1_IMAGES = SCRIPTS_DIR / "03_download_images.py"

# Stage 2 - 6 (exams only)
# Stage 2 runs locally via qa_ingest (backend 'openai', no GPU) — see run_stage2.
STAGE2_OUTPUT_NAME = "dataset_qa_all.json"  # ALL records — canonical Stage 3 input
# Stage 2 also splits records on question_format_confidence (the highest per-format
# probability) at --min-confidence (default 0.8) into these two side files. They are
# extra artifacts for inspection; dataset_qa_all.json stays the full set so Stage 3+
# are unaffected.
STAGE2_CONFIDENT_NAME = "dataset_qa_format_confident.json"        # conf >= threshold
STAGE2_LOW_CONF_NAME  = "dataset_qa_format_low_confidence.json"   # conf <  threshold
STAGE2_FORMAT_THRESHOLD = 0.8
STAGE3_OUTPUT_NAME = "dataset_qa_normalized.json"  # written by 05_normalize_topics.py
STAGE3_SCRIPT   = SCRIPTS_DIR / "05_normalize_topics.py"
STAGE4_SCRIPT   = SCRIPTS_DIR / "06_clean.py"
STAGE5_SCRIPT   = SCRIPTS_DIR / "07_classify_difficulty.py"
STAGE6_SCRIPT   = SCRIPTS_DIR / "08_filter_confident.py"

QA_JSON          = _EXAMS_AGGR / "dataset_qa_all.json"
NORMALIZED_JSON  = _EXAMS_NORMALIZED / "dataset_qa_normalized.json"
CLEANED_JSON     = _EXAMS_CURATED / "cleaned.json"
LLM_LABELED_JSON = _EXAMS_LLM_LABELED / "labeled_llm.json"


def _apply_data_root(dataset: str, root: Path) -> None:
    """Repoint `dataset`'s stage dirs/files at `root` instead of data/<dataset>/.

    `root` becomes the dataset root, so its stage subfolders are root/01_raw,
    root/02_standardized, … (same layout data/exams/ uses). Reassigns the module
    globals the stage runners read at call time; call once in main() before any stage
    runs. Used by --data-root so e.g. mock_data/ can be processed without touching
    the real data/exams/ tree."""
    global _EXAMS_RAW, _EXAMS_PROCESSED, _EXAMS_AGGR, _EXAMS_NORMALIZED
    global _EXAMS_CURATED, _EXAMS_LLM_LABELED, _EXAMS_CONFIDENT
    global RAW_DIR, PROCESSED_DIR, AGGREGATED_DIR, NORMALIZED_DIR
    global CURATED_DIR, LLM_LABELED_DIR, CONFIDENT_DIR
    global QA_JSON, NORMALIZED_JSON, CLEANED_JSON, LLM_LABELED_JSON
    global _DOCS_RAW, _DOCS_PROCESSED

    if dataset == "exams":
        _EXAMS_RAW         = root / "01_raw"
        _EXAMS_PROCESSED   = root / "02_standardized"
        _EXAMS_AGGR        = root / "03_aggregated"
        _EXAMS_NORMALIZED  = root / "04_normalized"
        _EXAMS_CURATED     = root / "05_curated"
        _EXAMS_LLM_LABELED = root / "06_llm_labeled"
        _EXAMS_CONFIDENT   = root / "07_confident"
        RAW_DIR         = _EXAMS_RAW
        PROCESSED_DIR   = _EXAMS_PROCESSED
        AGGREGATED_DIR  = _EXAMS_AGGR
        NORMALIZED_DIR  = _EXAMS_NORMALIZED
        CURATED_DIR     = _EXAMS_CURATED
        LLM_LABELED_DIR = _EXAMS_LLM_LABELED
        CONFIDENT_DIR   = _EXAMS_CONFIDENT
        QA_JSON          = _EXAMS_AGGR / "dataset_qa_all.json"
        NORMALIZED_JSON  = _EXAMS_NORMALIZED / "dataset_qa_normalized.json"
        CLEANED_JSON     = _EXAMS_CURATED / "cleaned.json"
        LLM_LABELED_JSON = _EXAMS_LLM_LABELED / "labeled_llm.json"
    else:  # documents
        _DOCS_RAW       = root / "01_raw"
        _DOCS_PROCESSED = root / "02_standardized"


STAGE_LABELS = {
    1: ("Standardize",         "01_raw → 02_standardized"),
    2: ("Build Q&A dataset",   "02_standardized → 03_aggregated"),
    3: ("Normalize topics",    "03_aggregated → 04_normalized"),
    4: ("Clean",               "04_normalized → 05_curated"),
    5: ("Classify difficulty", "05_curated → 06_llm_labeled"),
    6: ("Filter by confidence", "06_llm_labeled → 07_confident"),
}


# ---------------------------------------------------------------------------
# Interactive menus
# ---------------------------------------------------------------------------

def choose_dataset() -> str:
    """Ask the user which dataset they want to process. Returns 'documents' or 'exams'."""
    print("\nWhich dataset do you want to process?\n")
    print("  1. Documents  (data/documents/)  — runs scripts 01 → 03 only")
    print("  2. Exams      (data/exams/)       — full pipeline (stages 1 – 6)")
    prompt = "\nEnter number: "
    while True:
        choice = input(prompt).strip()
        prompt = "Invalid — enter 1 or 2: "
        if choice == "1":
            return "documents"
        if choice == "2":
            return "exams"


def choose_stages() -> list[int]:
    print("\nWhich stage(s) do you want to run?\n")
    for n, (name, path) in STAGE_LABELS.items():
        print(f"  {n}. Stage {n} — {name}  ({path})")
    all_opt = len(STAGE_LABELS) + 1
    print(f"  {all_opt}. All stages")

    prompt = "\nEnter number(s) separated by commas (e.g. 1,3) or press Enter for all: "
    while True:
        raw = input(prompt).strip()
        prompt = (f"Invalid — enter numbers 1–{len(STAGE_LABELS)} "
                  f"(or {all_opt} for all), separated by commas: ")
        if not raw:
            return list(STAGE_LABELS)
        tokens = [t.strip() for t in raw.replace(" ", ",").split(",") if t.strip()]
        selected = []
        valid = True
        for t in tokens:
            if t.isdigit():
                n = int(t)
                if n == all_opt:
                    return list(STAGE_LABELS)
                if n in STAGE_LABELS:
                    if n not in selected:
                        selected.append(n)
                    continue
            valid = False
            break
        if valid and selected:
            return sorted(selected)


def list_folders(raw_dir: Path, processed_dir: Path) -> list[str]:
    folders: set[str] = set()
    for base in (raw_dir, processed_dir):
        if base.exists():
            folders.update(p.name for p in base.iterdir() if p.is_dir())
    return sorted(folders)


def choose_folder(raw_dir: Path, processed_dir: Path) -> str | None:
    """Interactive menu. Returns folder name, or None for ALL."""
    folders = list_folders(raw_dir, processed_dir)
    if not folders:
        sys.exit(f"No subfolders found under {raw_dir} or {processed_dir}.")

    print("\nWhich folder do you want to process?\n")
    for i, f in enumerate(folders, 1):
        print(f"  {i}. {f}")
    all_opt = len(folders) + 1
    print(f"  {all_opt}. ALL folders")

    prompt = "\nEnter number: "
    while True:
        choice = input(prompt).strip()
        prompt = "Invalid — enter one of the numbers above: "
        if choice.isdigit():
            n = int(choice)
            if 1 <= n <= len(folders):
                return folders[n - 1]
            if n == all_opt:
                return None


# ---------------------------------------------------------------------------
# Stage runners
# ---------------------------------------------------------------------------

def _run(cmd: list[str], cwd: Path | None = None) -> None:
    result = subprocess.run(cmd, cwd=str(cwd) if cwd else None)
    if result.returncode != 0:
        script = Path(cmd[1] if len(cmd) > 1 else cmd[0]).name
        sys.exit(f"\n✗ {script} failed (exit {result.returncode}). Pipeline stopped.")


def _header(label: str) -> None:
    print(f"\n{'=' * 64}\n▶  {label}\n{'=' * 64}")


def run_stage0(args: argparse.Namespace) -> None:
    _header("Stage 0 — Scrape MIT OCW  (MIT OCW search → 01_raw)")
    cmd = [sys.executable, str(_S0_SCRAPE)]
    if args.keyword:
        cmd += ["--keyword", args.keyword]
    if args.force:
        cmd.append("--force")
    _run(cmd)


def run_stage1(folder: str | None, args: argparse.Namespace,
               processed_dir: Path = _EXAMS_PROCESSED,
               raw_dir: Path = _EXAMS_RAW) -> None:
    _header(f"Stage 1 — Standardize  ({folder or 'ALL folders'})")

    base_folder_flag = ["--folder", folder] if folder else []
    dir_flags = ["--raw-dir", str(raw_dir), "--processed-dir", str(processed_dir)]

    # 01 pdf → md
    cmd1 = [sys.executable, str(_S1_PDF)] + base_folder_flag + dir_flags + ["--no-zip"]
    if args.force:
        cmd1.append("--force")
    if args.no_diagrams:
        cmd1.append("--no-diagrams")
    if args.llm:
        cmd1 += ["--llm", args.llm]
    if args.ollama_model:
        cmd1 += ["--ollama-model", args.ollama_model]
    if getattr(args, "openai_base_url", None):
        cmd1 += ["--openai-base-url", args.openai_base_url]
    if getattr(args, "openai_model", None):
        cmd1 += ["--openai-model", args.openai_model]
    print(f"\n  ▷  {_S1_PDF.name}  {' '.join(cmd1[3:])}")
    _run(cmd1)

    # 02 postprocess
    cmd2 = [sys.executable, str(_S1_POST)] + base_folder_flag + ["--processed-dir", str(processed_dir)]
    print(f"\n  ▷  {_S1_POST.name}  {' '.join(cmd2[3:])}")
    _run(cmd2)

    # 03 images
    if not args.no_images:
        cmd3 = [sys.executable, str(_S1_IMAGES)] + base_folder_flag + ["--processed-dir", str(processed_dir)]
        if args.force:
            cmd3.append("--force")
        print(f"\n  ▷  {_S1_IMAGES.name}  {' '.join(cmd3[3:])}")
        _run(cmd3)

    if not args.no_zip:
        _create_zip(folder, processed_dir)


def _load_dotenv(path: Path = ROOT / ".env") -> None:
    """Minimal .env loader so backend='openai' finds OPENAI_API_KEY/OPENAI_BASE_URL
    without adding a python-dotenv dependency. Existing env vars win (setdefault)."""
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def run_stage2(args: argparse.Namespace) -> None:
    """Build the Q&A dataset locally with an OpenAI-compatible (default) or Ollama
    model — no GPU. Walks 02_standardized, extracts Q&A via qa_ingest, writes the
    aggregated JSON to 03_aggregated."""
    backend = args.stage2_backend
    model = args.stage2_model or ("gpt-4o-mini" if backend == "openai" else "deepseek-r1:8b")
    _header(f"Stage 2 — Build Q&A dataset ({backend}: {model})  "
            "(02_standardized → 03_aggregated)")

    _load_dotenv()
    if backend == "openai" and not os.environ.get("OPENAI_API_KEY"):
        sys.exit("\n✗ backend 'openai' needs OPENAI_API_KEY — put it in .env or the environment.")

    sys.path.insert(0, str(ROOT / "lib"))
    import qa_ingest

    AGGREGATED_DIR.mkdir(parents=True, exist_ok=True)
    print(f"\n  ▷  ingest_dir({PROCESSED_DIR})  backend={backend}  model={model}")
    records = qa_ingest.ingest_dir(str(PROCESSED_DIR), backend=backend, model=model, verbose=True)

    # Full set — canonical input to Stage 3 (schema unchanged for downstream; the new
    # question_format_* fields are purely additive). Written ALWAYS so next stages run.
    out_path = AGGREGATED_DIR / STAGE2_OUTPUT_NAME
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, indent=2)
    print(f"\n  ✓  Wrote {len(records)} records → {out_path}")

    # Split by question_format_confidence (highest per-format probability) at the
    # threshold into two side files: confident vs. low-confidence (for review).
    threshold = args.min_confidence if args.min_confidence is not None else STAGE2_FORMAT_THRESHOLD
    confident = [r for r in records if (r.get("question_format_confidence") or 0.0) >= threshold]
    low_conf  = [r for r in records if (r.get("question_format_confidence") or 0.0) <  threshold]
    for name, subset in ((STAGE2_CONFIDENT_NAME, confident),
                         (STAGE2_LOW_CONF_NAME, low_conf)):
        path = AGGREGATED_DIR / name
        with open(path, "w", encoding="utf-8") as f:
            json.dump(subset, f, ensure_ascii=False, indent=2)
        print(f"  ✓  Wrote {len(subset):4d} records → {path}")
    print(f"  (question_format split at confidence ≥ {threshold}: "
          f"{len(confident)} confident, {len(low_conf)} low-confidence)")


def run_stage3(args: argparse.Namespace) -> None:
    """Normalize topic/sub_topic onto the curated taxonomy via an LLM (05_normalize_topics.py).
    Reads the aggregated Q&A JSON; the model reports a labeling probability per
    assignment and records are split on --min-confidence (default 0.8) into a
    confident file (dataset_qa_normalized.json) and a low-confidence file, both in
    04_normalized."""
    backend = args.stage3_backend
    model = args.stage3_model or ("gpt-4o-mini" if backend == "openai" else "deepseek-r1:8b")
    _header(f"Stage 3 — Normalize topics ({backend}: {model})  "
            "(03_aggregated → 04_normalized)")
    if not QA_JSON.exists():
        sys.exit(
            f"\n✗ Stage 3 requires {QA_JSON}\n"
            "  Run Stage 2 first to generate the aggregated Q&A JSON."
        )
    NORMALIZED_DIR.mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, "-u", str(STAGE3_SCRIPT),
           "--input", str(QA_JSON), "--outdir", str(NORMALIZED_DIR),
           "--backend", backend]
    if args.stage3_model:
        cmd += ["--model", args.stage3_model]
    if args.min_confidence is not None:
        cmd += ["--min-confidence", str(args.min_confidence)]
    _run(cmd)


def run_stage4(args: argparse.Namespace) -> None:
    _header("Stage 4 — Clean  (04_normalized → 05_curated)")
    if not NORMALIZED_JSON.exists():
        sys.exit(
            f"\n✗ Stage 4 requires {NORMALIZED_JSON}\n"
            "  Run Stage 3 first to generate the normalized Q&A JSON."
        )
    CURATED_DIR.mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, str(STAGE4_SCRIPT), str(NORMALIZED_JSON), "--outdir", str(CURATED_DIR)]
    if args.keep_rejected:
        cmd.append("--keep-rejected")
    _run(cmd)


def run_stage5(args: argparse.Namespace) -> None:
    backend = args.stage5_backend
    model = args.stage5_model or ("gpt-4o-mini" if backend == "openai" else "deepseek-r1:8b")
    _header(f"Stage 5 — Classify difficulty ({backend}: {model})  "
            "(05_curated → 06_llm_labeled)")
    if not CLEANED_JSON.exists():
        sys.exit(
            f"\n✗ Stage 5 requires {CLEANED_JSON}\n"
            "  Run Stage 4 first to generate the cleaned-records JSON."
        )
    _load_dotenv()
    if backend == "openai" and not os.environ.get("OPENAI_API_KEY"):
        sys.exit("\n✗ backend 'openai' needs OPENAI_API_KEY — put it in .env or the environment.")
    LLM_LABELED_DIR.mkdir(parents=True, exist_ok=True)
    # -u: unbuffered stdout, so progress prints live even if this run is piped/redirected
    # (e.g. `| tee log.txt`) rather than only when stdout happens to be an interactive TTY.
    cmd = [sys.executable, "-u", str(STAGE5_SCRIPT),
           "--input", str(CLEANED_JSON), "--outdir", str(LLM_LABELED_DIR),
           "--backend", backend]
    if args.stage5_model:
        cmd += ["--model", args.stage5_model]
    if args.min_confidence is not None:
        cmd += ["--min-confidence", str(args.min_confidence)]
    if args.keep_rejected:
        cmd.append("--keep-rejected")
    if args.force:
        cmd.append("--force")
    _run(cmd)


def run_stage6(args: argparse.Namespace) -> None:
    _header("Stage 6 — Filter by confidence  (06_llm_labeled → 07_confident)")
    if not LLM_LABELED_JSON.exists():
        sys.exit(
            f"\n✗ Stage 6 requires {LLM_LABELED_JSON}\n"
            "  Run Stage 5 first to generate the LLM-classified records."
        )
    CONFIDENT_DIR.mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, str(STAGE6_SCRIPT), str(LLM_LABELED_JSON), "--outdir", str(CONFIDENT_DIR)]
    if args.keep_rejected:
        cmd.append("--keep-rejected")
    if args.min_confidence is not None:
        cmd += ["--min-confidence", str(args.min_confidence)]
    _run(cmd)


def _create_zip(folder: str | None, processed_dir: Path = _EXAMS_PROCESSED) -> None:
    scope = processed_dir / folder if folder else processed_dir
    zip_name = f"processed_md_{folder}.zip" if folder else "processed_md.zip"
    zip_path = processed_dir.parent / zip_name
    if zip_path.exists():
        zip_path.unlink()
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for md in scope.rglob("*.md"):
            zf.write(md, md.relative_to(processed_dir))
    print(f"\n  Created zip: {zip_path}")


# ---------------------------------------------------------------------------
# Documents-dataset pipeline  (scripts 01 – 03 only)
# ---------------------------------------------------------------------------

def run_documents_pipeline(args: argparse.Namespace) -> None:
    """Process the documents dataset: runs scripts 01 → 03 then optionally zips."""
    _header("Documents pipeline  (data/documents/  —  scripts 01 → 03)")

    # Resolve folder interactively if not provided via CLI
    if getattr(args, "all", False):
        folder: str | None = None
    elif args.folder:
        folder = args.folder
    else:
        folder = choose_folder(_DOCS_RAW, _DOCS_PROCESSED)

    print(f"\n→ Folder: {folder or 'ALL'}")

    base_folder_flag = ["--folder", folder] if folder else []
    dir_flags = ["--raw-dir", str(_DOCS_RAW), "--processed-dir", str(_DOCS_PROCESSED)]

    # 01 pdf → md
    cmd1 = [sys.executable, str(_S1_PDF)] + base_folder_flag + dir_flags + ["--no-zip"]
    if args.force:
        cmd1.append("--force")
    if args.no_diagrams:
        cmd1.append("--no-diagrams")
    if args.llm:
        cmd1 += ["--llm", args.llm]
    if args.ollama_model:
        cmd1 += ["--ollama-model", args.ollama_model]
    if getattr(args, "openai_base_url", None):
        cmd1 += ["--openai-base-url", args.openai_base_url]
    if getattr(args, "openai_model", None):
        cmd1 += ["--openai-model", args.openai_model]
    print(f"\n  ▷  {_S1_PDF.name}  {' '.join(cmd1[3:])}")
    _run(cmd1)

    # 02 postprocess
    cmd2 = [sys.executable, str(_S1_POST)] + base_folder_flag + ["--processed-dir", str(_DOCS_PROCESSED)]
    print(f"\n  ▷  {_S1_POST.name}  {' '.join(cmd2[3:])}")
    _run(cmd2)

    # 03 images
    if not args.no_images:
        cmd3 = [sys.executable, str(_S1_IMAGES)] + base_folder_flag + ["--processed-dir", str(_DOCS_PROCESSED)]
        if args.force:
            cmd3.append("--force")
        print(f"\n  ▷  {_S1_IMAGES.name}  {' '.join(cmd3[3:])}")
        _run(cmd3)

    if not args.no_zip:
        _create_zip(folder, _DOCS_PROCESSED)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    ap = argparse.ArgumentParser(description="Run the PDF/MD → curated dataset pipeline.")
    ap.add_argument("--dataset", choices=["documents", "exams"], default=None,
                    help="Which dataset to process (skips the dataset menu).")
    ap.add_argument("--data-root", default=None,
                    help="Override the dataset root (default data/<dataset>/). Its stage "
                         "subfolders are <root>/01_raw, 02_standardized, … . Relative paths "
                         "resolve against the repo root. E.g. --data-root mock_data.")
    ap.add_argument("--stages", nargs="+", metavar="N",
                    help='Exams only — stages to run: 1, 2, 3, 4, 5, 6, or "all". Skips the interactive menu.')
    # Stage 0 options (apply to both datasets, runs before the dataset menu)
    ap.add_argument("--scrape", action="store_true",
                    help="Stage 0: search & download MIT OCW PDFs into 01_raw before processing.")
    ap.add_argument("--keyword", default=None,
                    help="Stage 0: MIT OCW search keyword or course URL (skips the prompt; implies --scrape).")
    # Stage 1 options (apply to both datasets)
    ap.add_argument("--folder", default=None, help="Stage 1: process this subfolder (skips folder prompt).")
    ap.add_argument("--all", action="store_true", help="Stage 1: process all subfolders.")
    ap.add_argument("--force", action="store_true", help="Re-do existing outputs / re-download images.")
    ap.add_argument("--llm", choices=["gemini", "ollama", "openai", "none"], default=None,
                    help="Stage 1: LLM backend for math repair.")
    ap.add_argument("--ollama-model", default=None, help="Stage 1: Ollama model (when --llm ollama).")
    ap.add_argument("--openai-base-url", default=None,
                    help="Stage 1: base URL for OpenAI-compatible server (when --llm openai).")
    ap.add_argument("--openai-model", default=None,
                    help="Stage 1: model name for the OpenAI-compatible server (when --llm openai).")
    ap.add_argument("--no-diagrams", action="store_true", help="Stage 1: skip PyMuPDF figure crop.")
    ap.add_argument("--no-images", action="store_true", help="Stage 1: skip remote-image download.")
    ap.add_argument("--no-zip", action="store_true", help="Stage 1: skip the intermediate zip.")
    # Stage 2 options (exams only)
    ap.add_argument("--stage2-backend", choices=["openai", "ollama"], default="openai",
                     help="Stage 2 (exams): extraction backend. 'openai' (default) runs locally via "
                          "an OpenAI-compatible API (key from .env, no GPU); 'ollama' a local model.")
    ap.add_argument("--stage2-model", default=None,
                     help="Stage 2: model name (default gpt-4o-mini for openai, deepseek-r1:8b for ollama).")
    # Stage 3 options (exams only)
    ap.add_argument("--stage3-backend", choices=["openai", "ollama"], default="openai",
                     help="Stage 3 (exams): topic-normalization backend. 'openai' (default) runs locally "
                          "via an OpenAI-compatible API (key from .env, no GPU); 'ollama' a local model.")
    ap.add_argument("--stage3-model", default=None,
                     help="Stage 3: model name (default gpt-4o-mini for openai, deepseek-r1:8b for ollama).")
    # Stage 5 options (exams only)
    ap.add_argument("--stage5-backend", choices=["openai", "ollama"], default="openai",
                     help="Stage 5 (exams): difficulty-classification backend. 'openai' (default) runs "
                          "via an OpenAI-compatible API (key from .env, no GPU); 'ollama' a local model.")
    ap.add_argument("--stage5-model", default=None,
                     help="Stage 5: model name (default gpt-4o-mini for openai, deepseek-r1:8b for ollama).")
    # Stage 4 & 6 options (exams only)
    ap.add_argument("--keep-rejected", action="store_true",
                     help="Stage 4, 5 & 6 (exams): also write the discarded/low-confidence records.")
    ap.add_argument("--min-confidence", type=float, default=None,
                     help="Stage 2, 3, 5 & 6 (exams): confidence cutoff (default: 0.8). Stage 2 splits on "
                          "question_format_confidence; Stage 3 splits on label_confidence; Stage 5 (folded-in "
                          "filter) and Stage 6 split on difficulty_confidence.")
    args = ap.parse_args()

    # ------------------------------------------------------------------ #
    # Step 0 — scrape MIT OCW (optional, feeds either dataset's 01_raw)  #
    # ------------------------------------------------------------------ #
    if args.scrape or args.keyword:
        run_stage0(args)

    # ------------------------------------------------------------------ #
    # Step 1 — choose dataset                                             #
    # ------------------------------------------------------------------ #
    dataset = args.dataset or choose_dataset()
    print(f"\n→ Dataset: {dataset}")

    if args.data_root:
        root = Path(args.data_root)
        if not root.is_absolute():
            root = ROOT / root
        _apply_data_root(dataset, root)
        print(f"→ Data root override: {root}")

    # ------------------------------------------------------------------ #
    # Step 2 — branch on dataset                                          #
    # ------------------------------------------------------------------ #
    if dataset == "documents":
        # Documents mode: always runs scripts 01 → 03 only; no stage menu.
        run_documents_pipeline(args)

    else:
        # Exams mode: full six-stage pipeline.
        if args.stages:
            raw = args.stages
            if len(raw) == 1 and raw[0].lower() == "all":
                stages = list(STAGE_LABELS)
            else:
                stages = []
                for s in raw:
                    if s.isdigit() and int(s) in STAGE_LABELS:
                        stages.append(int(s))
                    else:
                        ap.error(f"Unknown stage '{s}'. Valid values: 1, 2, 3, 4, 5, 6, all.")
                stages = sorted(set(stages))
        else:
            stages = choose_stages()

        print(f"\n→ Running stage(s): {', '.join(str(s) for s in stages)}")

        # Stage 1 folder resolution (only needed if stage 1 is selected)
        folder: str | None = None
        if 1 in stages:
            if args.all:
                folder = None
            elif args.folder:
                folder = args.folder
            else:
                folder = choose_folder(_EXAMS_RAW, _EXAMS_PROCESSED)

        # Run selected stages
        for stage in stages:
            if stage == 1:
                run_stage1(folder, args, _EXAMS_PROCESSED, _EXAMS_RAW)
            elif stage == 2:
                run_stage2(args)
            elif stage == 3:
                run_stage3(args)
            elif stage == 4:
                run_stage4(args)
            elif stage == 5:
                run_stage5(args)
            elif stage == 6:
                run_stage6(args)

    print("\n✅ Pipeline complete.")


if __name__ == "__main__":
    main()
