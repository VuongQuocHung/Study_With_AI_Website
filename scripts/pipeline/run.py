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
                Stage 6  08_filter_confident.py   (OPTIONAL — not in the default flow)
                         06_llm_labeled → 07_confident
                         Standalone re-threshold of Stage 5's labels (no LLM). Stage 5
                         already writes confident_llm.json at --min-confidence, so at the
                         same cutoff Stage 6 just duplicates it. Run it explicitly
                         (--stages 6) only to re-filter at a NEW cutoff without
                         re-classifying. The default pipeline / "all stages" is 1–5.

A Markdown report (report/pipeline_report.md) plus a machine-readable sidecar
(report/pipeline_stats.json) are written after every stage. The sidecar ACCUMULATES,
so running stages step-by-step (separate invocations) still yields one report covering
all stages, each annotated with its model/criteria. Use --fresh-report to start over.

Usage:
    python scripts/pipeline/run.py                          # interactive dataset + folder/stage picker
    python scripts/pipeline/run.py --dataset documents      # documents mode, skips dataset menu
    python scripts/pipeline/run.py --dataset exams          # exams mode, skips dataset menu
    python scripts/pipeline/run.py --dataset exams --stages 1 --folder deep_learning --llm ollama --force
    python scripts/pipeline/run.py --dataset exams --data-root mock_data --stages 2 3 4 5 6
    python scripts/pipeline/run.py --scrape --keyword "deep learning" --dataset exams --stages 1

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
import time
import zipfile
from datetime import datetime
from pathlib import Path

SCRIPTS_DIR = Path(__file__).parent          # scripts/pipeline/
ROOT = SCRIPTS_DIR.parent.parent             # repo root (scripts/pipeline/ → repo)

# Shared resume/checkpoint helper (lib/checkpoint.py) — used by Stage 2's in-process
# ingest and surfaced to Stages 3 & 5 (subprocess) via pass-through flags.
sys.path.insert(0, str(ROOT / "lib"))
import checkpoint  # noqa: E402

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
STAGE2_CHECKPOINT_NAME = ".stage2_checkpoint.json"  # per-file ingest resume (03_aggregated/)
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
    6: ("Filter by confidence (optional re-threshold)", "06_llm_labeled → 07_confident"),
}

# Canonical pipeline = stages 1–5. Stage 5 already folds in the confidence filter
# (writes confident_llm.json), so Stage 6 (08_filter_confident.py) only re-applies
# the same cutoff and duplicates that file. It is therefore NOT part of the default
# flow / "all stages" — keep it for re-thresholding at a NEW --min-confidence via an
# explicit `--stages 6`.
DEFAULT_STAGES = [s for s in STAGE_LABELS if s != 6]

# Per-stage model / criteria captured by the stage runners (keyed by stage number),
# so the report records HOW each stage ran — backend, model, confidence cutoff — not
# just how many records it produced. Read by record_stage() into the persisted stats.
STAGE_META: dict[int, list[tuple[str, object]]] = {}

# Sidecar stats file. record_stage() merges each stage's metrics+meta into this file
# so results ACCUMULATE across separate `run.py` invocations (step-by-step runs);
# write_report() rebuilds pipeline_report.md from it. Re-running a stage replaces just
# that stage's entry.
STATS_JSON_NAME = "pipeline_stats.json"

# Per-stage Markdown reports live under report/stages/stage_<n>.md (one file per stage),
# written alongside the aggregated pipeline_report.md by write_stage_report().
STAGES_REPORT_SUBDIR = "stages"


# ---------------------------------------------------------------------------
# Per-stage statistics & final report
# ---------------------------------------------------------------------------

def _count_records(path: Path) -> int | None:
    """Number of entries in a JSON array file, 1 for a JSON object, or None if the
    file is missing/unreadable."""
    if not path.exists():
        return None
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (json.JSONDecodeError, OSError):
        return None
    return len(data) if isinstance(data, (list, dict)) else 1


def _count_files(base: Path, pattern: str, folder: str | None = None) -> int:
    """Recursively count files matching `pattern` under base (or base/folder)."""
    scope = (base / folder) if folder else base
    return sum(1 for _ in scope.rglob(pattern)) if scope.exists() else 0


def _distribution(path: Path, key: str) -> dict[str, int]:
    """Count records by `key` in a JSON-array file (e.g. topic / difficulty).
    Returns {} if the file is missing/unreadable or not a list of objects."""
    if not path.exists():
        return {}
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (json.JSONDecodeError, OSError):
        return {}
    if not isinstance(data, list):
        return {}
    counts: dict[str, int] = {}
    for rec in data:
        if isinstance(rec, dict) and rec.get(key) is not None:
            counts[str(rec[key])] = counts.get(str(rec[key]), 0) + 1
    return dict(sorted(counts.items(), key=lambda kv: -kv[1]))


def _fmt(value: object) -> str:
    return "—  (not produced)" if value is None else str(value)


def _load_stats(report_dir: Path) -> list[dict]:
    """Load the accumulated per-stage stats (empty list if none yet/unreadable)."""
    p = report_dir / STATS_JSON_NAME
    if not p.exists():
        return []
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return []


def _save_stats(report_dir: Path, stats: list[dict]) -> None:
    report_dir.mkdir(parents=True, exist_ok=True)
    (report_dir / STATS_JSON_NAME).write_text(
        json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")


def _stage_metrics(stage: int, folder: str | None) -> list[tuple[str, object]]:
    """Inspect a stage's output dir and return (label, value) metrics for it."""
    if stage == 1:
        return [
            ("Source PDFs (01_raw)",            _count_files(RAW_DIR, "*.pdf", folder)),
            ("Standardized .md documents",      _count_files(PROCESSED_DIR, "*.md", folder)),
            ("Downloaded images",               _count_files(PROCESSED_DIR, "*.png", folder)
                                                + _count_files(PROCESSED_DIR, "*.jpg", folder)),
        ]
    if stage == 2:
        return [
            ("Q&A records (dataset_qa_all.json)", _count_records(AGGREGATED_DIR / STAGE2_OUTPUT_NAME)),
            ("  format-confident",                _count_records(AGGREGATED_DIR / STAGE2_CONFIDENT_NAME)),
            ("  format-low-confidence",           _count_records(AGGREGATED_DIR / STAGE2_LOW_CONF_NAME)),
        ]
    if stage == 3:
        metrics = [
            ("Normalized records (confident)",    _count_records(NORMALIZED_DIR / STAGE3_OUTPUT_NAME)),
            ("  low-confidence (review)",         _count_records(NORMALIZED_DIR / "dataset_qa_low_confidence.json")),
            ("  sub_topic-review (taxonomy gaps)", _count_records(NORMALIZED_DIR / "dataset_qa_subtopic_review.json")),
        ]
        for topic, n in _distribution(NORMALIZED_DIR / STAGE3_OUTPUT_NAME, "topic").items():
            metrics.append((f"  topic · {topic}", n))
        return metrics
    if stage == 4:
        return [
            ("Cleaned records (cleaned.json)",    _count_records(CURATED_DIR / "cleaned.json")),
            ("  rejected (if --keep-rejected)",   _count_records(CURATED_DIR / "rejected.json")),
        ]
    if stage == 5:
        metrics = [
            ("Labeled records (labeled_llm.json)", _count_records(LLM_LABELED_DIR / "labeled_llm.json")),
            ("  difficulty-confident",             _count_records(LLM_LABELED_DIR / "confident_llm.json")),
            ("  low-confidence (if kept)",         _count_records(LLM_LABELED_DIR / "low_confidence_llm.json")),
        ]
        for diff, n in _distribution(LLM_LABELED_DIR / "confident_llm.json", "difficulty").items():
            metrics.append((f"  difficulty · {diff} (confident)", n))
        return metrics
    if stage == 6:
        return [
            ("Confident records (confident_llm.json)", _count_records(CONFIDENT_DIR / "confident_llm.json")),
            ("  below-cutoff (if kept)",               _count_records(CONFIDENT_DIR / "low_confidence_llm.json")),
        ]
    return []


def _stage_section_lines(entry: dict) -> list[str]:
    """Render one stage's stats entry as Markdown lines (shared by the per-stage file
    and the aggregate report)."""
    status = entry.get("status", "ok")
    badge = {"ok": "✅ ok", "interrupted": "⛔ interrupted"}.get(status, status)
    lines = [
        f"## Stage {entry['stage']} — {entry['title']}",
        f"`{entry['path']}`",
        "",
        f"- **Status:** {badge}",
    ]
    if entry.get("duration_sec") is not None:
        lines.append(f"- **Duration:** {entry['duration_sec']:.1f}s")
    if entry.get("error"):
        lines.append(f"- **Error:** {entry['error']}")
    for label, value in entry.get("meta", []):
        lines.append(f"- **{label}:** {value}")
    lines.append("")
    lines += ["| Metric | Count |", "| --- | --- |"]
    lines += [f"| {label} | {_fmt(value)} |" for label, value in entry["metrics"]]
    lines += ["", f"_Last run: {entry.get('generated', '—')}_"]
    return lines


def write_stage_report(entry: dict, report_dir: Path = ROOT / "report") -> None:
    """Write a standalone Markdown report for a single stage to
    report/stages/stage_<n>.md."""
    stages_dir = report_dir / STAGES_REPORT_SUBDIR
    stages_dir.mkdir(parents=True, exist_ok=True)
    out = stages_dir / f"stage_{entry['stage']}.md"
    lines = [f"# Stage {entry['stage']} Report", "",
             f"- **Updated:** {entry.get('generated', '—')}", ""]
    lines += _stage_section_lines(entry)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"📄  Stage {entry['stage']} report → {out}")


def record_stage(stage: int, folder: str | None, report_dir: Path = ROOT / "report",
                 *, status: str = "ok", error: str | None = None,
                 duration_sec: float | None = None) -> None:
    """Collect a stage's output metrics + model/criteria, print a summary block, merge
    it into the persisted stats file (so results accumulate across separate runs), and
    write the stage's own report file. Re-running a stage replaces only its entry.

    `status` is "ok" or "interrupted"; an interrupted stage is still recorded (with the
    error and whatever partial output its checkpoint left on disk) instead of vanishing
    from the report."""
    title, path = STAGE_LABELS[stage]
    metrics = _stage_metrics(stage, folder)
    meta = STAGE_META.get(stage, [])
    entry = {
        "stage": stage,
        "title": title,
        "path": path,
        "status": status,
        "duration_sec": round(duration_sec, 1) if duration_sec is not None else None,
        "error": error,
        "meta": [list(m) for m in meta],
        "metrics": [list(m) for m in metrics],
        "generated": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }

    flag = "" if status == "ok" else f"  [{status}]"
    print(f"\n  ┄┄ Stage {stage} summary — {title}  ({path}){flag} ┄┄")
    for label, value in meta:
        print(f"     {label:<40} {value}")
    for label, value in metrics:
        print(f"     {label:<40} {_fmt(value)}")

    stats = [e for e in _load_stats(report_dir) if e.get("stage") != stage]
    stats.append(entry)
    stats.sort(key=lambda e: e["stage"])
    _save_stats(report_dir, stats)
    write_stage_report(entry, report_dir)


def write_report(dataset: str, report_dir: Path, *, folder: str | None = None,
                 doc_metrics: list[tuple[str, object]] | None = None) -> None:
    """Write a Markdown pipeline report. For exams it rebuilds from the accumulated
    sidecar stats (pipeline_stats.json), so every stage ever run — even across
    separate step-by-step invocations — appears, each with its model/criteria."""
    report_dir.mkdir(parents=True, exist_ok=True)
    report_path = report_dir / "pipeline_report.md"
    lines = [
        "# Pipeline Report",
        "",
        f"- **Updated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"- **Dataset:** {dataset}",
        f"- **Data root:** {(_DOCS_PROCESSED.parent if dataset == 'documents' else PROCESSED_DIR.parent)}",
    ]
    if folder is not None:
        lines.append(f"- **Folder:** {folder or 'ALL'}")
    lines.append("")

    if doc_metrics is not None:  # documents dataset (scripts 01–03 only)
        lines += ["## Documents pipeline", "", "| Metric | Count |", "| --- | --- |"]
        lines += [f"| {label} | {_fmt(value)} |" for label, value in doc_metrics]
    else:
        stats = _load_stats(report_dir)
        if not stats:
            lines.append("_No stages recorded yet._")
        for entry in stats:
            lines += _stage_section_lines(entry)
            lines.append("")

    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\n📄  Report written → {report_path}")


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
    print(f"  {all_opt}. All stages (1–5; Stage 6 is an optional re-threshold)")

    prompt = "\nEnter number(s) separated by commas (e.g. 1,3) or press Enter for all: "
    while True:
        raw = input(prompt).strip()
        prompt = (f"Invalid — enter numbers 1–{len(STAGE_LABELS)} "
                  f"(or {all_opt} for all), separated by commas: ")
        if not raw:
            return DEFAULT_STAGES
        tokens = [t.strip() for t in raw.replace(" ", ",").split(",") if t.strip()]
        selected = []
        valid = True
        for t in tokens:
            if t.isdigit():
                n = int(t)
                if n == all_opt:
                    return DEFAULT_STAGES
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
    STAGE_META[1] = [
        ("Folder", folder or "ALL"),
        ("Math-repair LLM", args.llm or "none"),
    ]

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
    threshold = args.min_confidence if args.min_confidence is not None else STAGE2_FORMAT_THRESHOLD
    STAGE_META[2] = [
        ("Extraction backend", backend),
        ("Model", model),
        ("Format-confidence threshold", threshold),
    ]

    _load_dotenv()
    if backend == "openai" and not os.environ.get("OPENAI_API_KEY"):
        sys.exit("\n✗ backend 'openai' needs OPENAI_API_KEY — put it in .env or the environment.")

    sys.path.insert(0, str(ROOT / "lib"))
    import qa_ingest

    AGGREGATED_DIR.mkdir(parents=True, exist_ok=True)

    # Per-file ingest checkpoint: a run killed mid-folder (lost connection / token
    # exhaustion) resumes from the last completed .md instead of re-ingesting all.
    ckpt_path = AGGREGATED_DIR / STAGE2_CHECKPOINT_NAME
    resume = checkpoint.resume_decision(
        ckpt_path, resume=args.resume, restart=args.restart, force=args.force,
        stage="2 — Build Q&A dataset")

    print(f"\n  ▷  ingest_dir({PROCESSED_DIR})  backend={backend}  model={model}")
    records = qa_ingest.ingest_dir(str(PROCESSED_DIR), backend=backend, model=model,
                                   verbose=True, checkpoint_path=str(ckpt_path), resume=resume)

    # Full set — canonical input to Stage 3 (schema unchanged for downstream; the new
    # question_format_* fields are purely additive). Written ALWAYS so next stages run.
    out_path = AGGREGATED_DIR / STAGE2_OUTPUT_NAME
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, indent=2)
    print(f"\n  ✓  Wrote {len(records)} records → {out_path}")

    # Split by question_format_confidence (highest per-format probability) at the
    # threshold (computed above for STAGE_META) into two side files: confident vs.
    # low-confidence (for review).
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

    # Ingest completed cleanly — drop the per-file checkpoint.
    checkpoint.clear(ckpt_path)


def _resume_flags(args: argparse.Namespace) -> list[str]:
    """Translate the global resume flags into the flags the stage subprocesses expect,
    so the run.py-level resume choice flows down to Stages 3 & 5."""
    flags: list[str] = []
    if getattr(args, "resume", False):
        flags.append("--resume")
    if getattr(args, "restart", False):
        flags.append("--restart")
    return flags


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
    STAGE_META[3] = [
        ("Normalization backend", backend),
        ("Model", model),
        ("Label-confidence threshold", args.min_confidence if args.min_confidence is not None else 0.7),
    ]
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
    if args.force:
        cmd.append("--force")
    cmd += _resume_flags(args)
    _run(cmd)


def run_stage4(args: argparse.Namespace) -> None:
    _header("Stage 4 — Clean  (04_normalized → 05_curated)")
    STAGE_META[4] = [("Method", "rule-based clean & dedup (no LLM)")]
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
    STAGE_META[5] = [
        ("Classification backend", backend),
        ("Model", model),
        ("Difficulty-confidence threshold", args.min_confidence if args.min_confidence is not None else 0.7),
    ]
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
    cmd += _resume_flags(args)
    _run(cmd)


def run_stage6(args: argparse.Namespace) -> None:
    _header("Stage 6 — Filter by confidence  (06_llm_labeled → 07_confident)")
    STAGE_META[6] = [
        ("Method", "re-threshold of Stage 5 labels (no LLM)"),
        ("Difficulty-confidence threshold", args.min_confidence if args.min_confidence is not None else 0.8),
    ]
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

    # Per-step summary + final report (documents mode runs scripts 01–03 only).
    doc_metrics = [
        ("Source PDFs (01_raw)",       _count_files(_DOCS_RAW, "*.pdf", folder)),
        ("Standardized .md documents", _count_files(_DOCS_PROCESSED, "*.md", folder)),
        ("Downloaded images",          _count_files(_DOCS_PROCESSED, "*.png", folder)
                                       + _count_files(_DOCS_PROCESSED, "*.jpg", folder)),
    ]
    print("\n  ┄┄ Documents pipeline summary ┄┄")
    for label, value in doc_metrics:
        print(f"     {label:<40} {_fmt(value)}")
    write_report("documents", ROOT / "report", folder=folder, doc_metrics=doc_metrics)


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
    ap.add_argument("--resume", action="store_true",
                    help="Stages 2/3/5 (exams): resume from a checkpoint without prompting "
                         "(use after a run was interrupted by a lost connection / token limit).")
    ap.add_argument("--restart", action="store_true",
                    help="Stages 2/3/5 (exams): discard any checkpoint and start the stage over.")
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
    ap.add_argument("--fresh-report", action="store_true",
                     help="Exams: wipe the accumulated report/pipeline_stats.json before running, so a "
                          "full re-run starts a clean report instead of merging into the previous one.")
    ap.add_argument("--min-confidence", type=float, default=None,
                     help="Stage 2, 3, 5 & 6 (exams): confidence cutoff (default: 0.8). Stage 2 splits on "
                          "question_format_confidence; Stage 3 splits on label_confidence; Stage 5 (folded-in "
                          "filter) and Stage 6 split on difficulty_confidence.")
    args = ap.parse_args()

    if args.resume and args.restart:
        ap.error("--resume and --restart are mutually exclusive.")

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
                stages = DEFAULT_STAGES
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

        if args.fresh_report:
            stats_path = ROOT / "report" / STATS_JSON_NAME
            stats_path.unlink(missing_ok=True)
            print(f"→ Fresh report: cleared {stats_path}")

        # Stage 1 folder resolution (only needed if stage 1 is selected)
        folder: str | None = None
        if 1 in stages:
            if args.all:
                folder = None
            elif args.folder:
                folder = args.folder
            else:
                folder = choose_folder(_EXAMS_RAW, _EXAMS_PROCESSED)

        # Run selected stages. record_stage() merges each stage into the persisted
        # stats and we rebuild the report after EVERY stage, so the report is saved
        # progressively and accumulates across separate (step-by-step) invocations.
        runners = {
            1: lambda: run_stage1(folder, args, _EXAMS_PROCESSED, _EXAMS_RAW),
            2: lambda: run_stage2(args),
            3: lambda: run_stage3(args),
            4: lambda: run_stage4(args),
            5: lambda: run_stage5(args),
            6: lambda: run_stage6(args),
        }
        for stage in stages:
            started = time.monotonic()
            try:
                runners[stage]()
            except (KeyboardInterrupt, SystemExit, Exception) as e:
                # A stage died (interrupt, lost connection, token exhaustion, subprocess
                # failure). Record what its checkpoint left on disk + the error so the
                # report shows the interruption instead of the stage silently vanishing,
                # then propagate. Re-running resumes from the checkpoint.
                err = e.code if isinstance(e, SystemExit) else f"{type(e).__name__}: {e}"
                if isinstance(e, KeyboardInterrupt):
                    err = "KeyboardInterrupt (user aborted)"
                record_stage(stage, folder, status="interrupted", error=str(err),
                             duration_sec=time.monotonic() - started)
                write_report(dataset, ROOT / "report", folder=folder)
                print(f"\n⛔ Stage {stage} interrupted — progress checkpointed. "
                      "Re-run the same command to resume.")
                raise
            record_stage(stage, folder, status="ok",
                         duration_sec=time.monotonic() - started)
            write_report(dataset, ROOT / "report", folder=folder)

    print("\n✅ Pipeline complete.")


if __name__ == "__main__":
    main()
