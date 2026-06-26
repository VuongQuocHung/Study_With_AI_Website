"""Pipeline runner — one command for the whole PDF/MD → curated dataset flow.

Stage 0 (optional, either dataset) discovers and downloads source PDFs:

    Stage 0     00_scrape_mit_ocw.py
                Search MIT OCW → data/{documents,exams}/01_raw/<course_slug>/
                (routes each course section to documents or exams by keyword)

Two dataset modes are supported:

    documents   Runs scripts 01–03 only (pdf → md → postprocess → images).
                Source:  data/documents/01_raw
                Output:  data/documents/02_standardized

    exams       Full five-stage pipeline.
                Stage 1  01_pdf_to_md.py + 02_postprocess_md.py + 03_download_images.py
                         01_raw → 02_standardized
                Stage 2  04_build_qa_dataset.ipynb
                         02_standardized → 03_aggregated
                Stage 3  05_clean_split.py
                         03_aggregated → 04_curated
                Stage 4  06_classify_difficulty.py
                         04_curated (unlabeled.json) → 05_llm_labeled
                Stage 5  07_filter_confident.py
                         05_llm_labeled → 06_confident

Usage:
    python scripts/run.py                          # interactive dataset + folder/stage picker
    python scripts/run.py --dataset documents      # documents mode, skips dataset menu
    python scripts/run.py --dataset exams          # exams mode, skips dataset menu
    python scripts/run.py --dataset exams --stages 1 --folder deep_learning --llm ollama --force
    python scripts/run.py --scrape --keyword "deep learning" --dataset exams --stages 1

Common flags:
    --dataset {documents,exams}   which dataset to process (skips the dataset menu)
    --stages N [N ...]      exams only: stages to run (1, 2, 3, 4, 5, or "all")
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
    --keep-rejected         stage 3 & 5 (exams): also write the discarded records
    --min-confidence FLOAT  stage 5: minimum difficulty_confidence to keep a record (default: 0.8)
"""

import argparse
import json
import re
import subprocess
import sys
import time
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
_EXAMS_CURATED   = _EXAMS_ROOT / "04_curated"
_EXAMS_LLM_LABELED = _EXAMS_ROOT / "05_llm_labeled"
_EXAMS_CONFIDENT   = _EXAMS_ROOT / "06_confident"

# Documents dataset — lives under data/documents/
_DOCS_ROOT       = ROOT / "data" / "documents"
_DOCS_RAW        = _DOCS_ROOT / "01_raw"
_DOCS_PROCESSED  = _DOCS_ROOT / "02_standardized"

# These are set dynamically in main() once the user picks a dataset.
RAW_DIR        = _EXAMS_RAW
PROCESSED_DIR  = _EXAMS_PROCESSED
AGGREGATED_DIR = _EXAMS_AGGR
CURATED_DIR    = _EXAMS_CURATED
LLM_LABELED_DIR = _EXAMS_LLM_LABELED
CONFIDENT_DIR   = _EXAMS_CONFIDENT

# Stage 0 (optional, either dataset — routes downloads by section keyword)
_S0_SCRAPE = SCRIPTS_DIR / "00_scrape_mit_ocw.py"

# Stage 1 sub-scripts (run in order)
_S1_PDF    = SCRIPTS_DIR / "01_pdf_to_md.py"
_S1_POST   = SCRIPTS_DIR / "02_postprocess_md.py"
_S1_IMAGES = SCRIPTS_DIR / "03_download_images.py"

# Stage 2 - 5 (exams only)
# Stage 2 runs on Kaggle's GPU, not locally: run.py pushes the notebook, polls the
# kernel status, and downloads the result. kernel-metadata.json (next to the notebook)
# names the kernel (id) and the GPU/dataset config Kaggle uses.
STAGE2_KERNEL_METADATA = SCRIPTS_DIR / "kernel-metadata.json"
STAGE2_OUTPUT_NAME     = "dataset_qa_all.json"  # written to /kaggle/working by the notebook
STAGE2_POLL_SECONDS    = 30
# KernelWorkerStatus values that mean the Kaggle run has stopped (success or not).
_KAGGLE_TERMINAL = {"COMPLETE", "ERROR", "CANCEL_ACKNOWLEDGED", "CANCEL_REQUESTED"}
STAGE3_SCRIPT   = SCRIPTS_DIR / "05_clean_split.py"
STAGE4_SCRIPT   = SCRIPTS_DIR / "06_classify_difficulty.py"
# 06_classify_difficulty.ipynb still exists for Kaggle's GPU bootstrap / interactive
# use, but run.py drives the .py twin directly so progress streams live to the
# terminal — nbconvert only writes cell output once the whole notebook finishes.
STAGE5_SCRIPT   = SCRIPTS_DIR / "07_filter_confident.py"

QA_JSON          = _EXAMS_AGGR / "dataset_qa_all.json"
UNLABELED_JSON   = _EXAMS_CURATED / "unlabeled.json"
LLM_LABELED_JSON = _EXAMS_LLM_LABELED / "labeled_llm.json"

STAGE_LABELS = {
    1: ("Standardize",         "01_raw → 02_standardized"),
    2: ("Build Q&A dataset",   "02_standardized → 03_aggregated"),
    3: ("Clean & split",       "03_aggregated → 04_curated"),
    4: ("Classify difficulty", "04_curated → 05_llm_labeled"),
    5: ("Filter by confidence", "05_llm_labeled → 06_confident"),
}


# ---------------------------------------------------------------------------
# Interactive menus
# ---------------------------------------------------------------------------

def choose_dataset() -> str:
    """Ask the user which dataset they want to process. Returns 'documents' or 'exams'."""
    print("\nWhich dataset do you want to process?\n")
    print("  1. Documents  (data/documents/)  — runs scripts 01 → 03 only")
    print("  2. Exams      (data/exams/)       — full pipeline (stages 1 – 3)")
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
        prompt = "Invalid — enter numbers from [1, 2, 3, or 4 for all], separated by commas: "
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


def _stage2_kernel_slug() -> str:
    """Read the Kaggle kernel id (<owner>/<name>) from kernel-metadata.json."""
    try:
        meta = json.loads(STAGE2_KERNEL_METADATA.read_text())
    except (OSError, json.JSONDecodeError) as e:
        sys.exit(f"\n✗ Cannot read {STAGE2_KERNEL_METADATA}: {e}")
    slug = meta.get("id")
    if not slug:
        sys.exit(f'\n✗ {STAGE2_KERNEL_METADATA} has no "id" field.')
    return slug


def _kaggle_kernel_status(slug: str) -> tuple[str, str]:
    """Return (STATE, raw_message) for the kernel.

    STATE is the upper-case KernelWorkerStatus name (e.g. RUNNING, COMPLETE), or ''
    if the CLI output didn't parse — in which case the caller shows the raw message.
    """
    res = subprocess.run(
        ["kaggle", "kernels", "status", slug],
        capture_output=True, text=True,
    )
    out = (res.stdout + "\n" + res.stderr).strip()
    # Normal form: '... has status "KernelWorkerStatus.RUNNING"'. Fall back to the
    # bare word after "status" for older/newer CLI phrasings.
    m = re.search(r"KernelWorkerStatus\.(\w+)", out) or re.search(r'status\s+"?([A-Za-z_]+)"?', out)
    return (m.group(1).upper() if m else ""), out


def run_stage2() -> None:
    _header("Stage 2 — Build Q&A dataset on Kaggle GPU  (02_standardized → 03_aggregated)")
    AGGREGATED_DIR.mkdir(parents=True, exist_ok=True)
    slug = _stage2_kernel_slug()

    # 1. Push the notebook — Kaggle queues a fresh GPU run from kernel-metadata.json.
    print(f"\n  ▷  Pushing kernel {slug} (folder: {SCRIPTS_DIR}) ...")
    _run(["kaggle", "kernels", "push", "-p", str(SCRIPTS_DIR)])

    # 2. Poll status until the run reaches a terminal state, streaming to the terminal.
    #    Grace sleep first: right after a push the API can still report the PREVIOUS
    #    version's COMPLETE for a few seconds; waiting lets it transition to QUEUED so
    #    we don't mistake a stale "done" for this run and download last time's output.
    print(f"\n  ▷  Polling every {STAGE2_POLL_SECONDS}s — Ctrl-C stops watching "
          f"(the Kaggle run keeps going).")
    print(f"     Live log: https://www.kaggle.com/code/{slug}\n")
    time.sleep(STAGE2_POLL_SECONDS)
    status = ""
    try:
        while True:
            status, raw = _kaggle_kernel_status(slug)
            print(f"     [{time.strftime('%H:%M:%S')}] {status or raw}")
            if status in _KAGGLE_TERMINAL:
                break
            time.sleep(STAGE2_POLL_SECONDS)
    except KeyboardInterrupt:
        sys.exit(
            f"\n  ⏸  Stopped watching — the kernel is still running on Kaggle.\n"
            f"     Check later:  kaggle kernels status {slug}\n"
            f"     Then fetch:   kaggle kernels output {slug} -p {AGGREGATED_DIR} "
            f'--file-pattern {STAGE2_OUTPUT_NAME}'
        )

    if status != "COMPLETE":
        sys.exit(
            f"\n✗ Kaggle run ended with status {status!r} — no output downloaded.\n"
            f"  Inspect the log: https://www.kaggle.com/code/{slug}"
        )

    # 3. Download just the target JSON back into 03_aggregated/ (-o forces re-download
    #    even if a stale local copy exists; --file-pattern skips the kernel log).
    print(f"\n  ▷  Run complete — downloading {STAGE2_OUTPUT_NAME} → {AGGREGATED_DIR}")
    _run([
        "kaggle", "kernels", "output", slug,
        "-p", str(AGGREGATED_DIR),
        "--file-pattern", STAGE2_OUTPUT_NAME,
        "-o",
    ])

    out_path = AGGREGATED_DIR / STAGE2_OUTPUT_NAME
    if not out_path.exists():
        sys.exit(
            f"\n✗ Expected {out_path} after download but it's missing.\n"
            f"  List outputs:  kaggle kernels output {slug} -p {AGGREGATED_DIR}"
        )
    print(f"\n  ✓  Saved {out_path}")


def run_stage3(args: argparse.Namespace) -> None:
    _header("Stage 3 — Clean & split  (03_aggregated → 04_curated)")
    if not QA_JSON.exists():
        sys.exit(
            f"\n✗ Stage 3 requires {QA_JSON}\n"
            "  Run Stage 2 first to generate the aggregated Q&A JSON."
        )
    CURATED_DIR.mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, str(STAGE3_SCRIPT), str(QA_JSON), "--outdir", str(CURATED_DIR)]
    if args.keep_rejected:
        cmd.append("--keep-rejected")
    _run(cmd)


def run_stage4(args: argparse.Namespace) -> None:
    _header("Stage 4 — Classify difficulty  (04_curated → 05_llm_labeled)")
    if not UNLABELED_JSON.exists():
        sys.exit(
            f"\n✗ Stage 4 requires {UNLABELED_JSON}\n"
            "  Run Stage 3 first to generate the unlabeled-records JSON."
        )
    LLM_LABELED_DIR.mkdir(parents=True, exist_ok=True)
    # -u: unbuffered stdout, so progress prints live even if this run is piped/redirected
    # (e.g. `| tee log.txt`) rather than only when stdout happens to be an interactive TTY.
    cmd = [sys.executable, "-u", str(STAGE4_SCRIPT),
           "--input", str(UNLABELED_JSON), "--outdir", str(LLM_LABELED_DIR)]
    if args.force:
        cmd.append("--force")
    _run(cmd)


def run_stage5(args: argparse.Namespace) -> None:
    _header("Stage 5 — Filter by confidence  (05_llm_labeled → 06_confident)")
    if not LLM_LABELED_JSON.exists():
        sys.exit(
            f"\n✗ Stage 5 requires {LLM_LABELED_JSON}\n"
            "  Run Stage 4 first to generate the LLM-classified records."
        )
    CONFIDENT_DIR.mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, str(STAGE5_SCRIPT), str(LLM_LABELED_JSON), "--outdir", str(CONFIDENT_DIR)]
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
    ap.add_argument("--stages", nargs="+", metavar="N",
                    help='Exams only — stages to run: 1, 2, 3, 4, 5, or "all". Skips the interactive menu.')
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
    # Stage 3 & 5 options (exams only)
    ap.add_argument("--keep-rejected", action="store_true",
                     help="Stage 3 & 5 (exams): also write the discarded records.")
    ap.add_argument("--min-confidence", type=float, default=None,
                     help="Stage 5 (exams): minimum difficulty_confidence to keep a record (default: 0.8).")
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

    # ------------------------------------------------------------------ #
    # Step 2 — branch on dataset                                          #
    # ------------------------------------------------------------------ #
    if dataset == "documents":
        # Documents mode: always runs scripts 01 → 03 only; no stage menu.
        run_documents_pipeline(args)

    else:
        # Exams mode: full three-stage pipeline — original flow unchanged.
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
                        ap.error(f"Unknown stage '{s}'. Valid values: 1, 2, 3, 4, 5, all.")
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
                run_stage2()
            elif stage == 3:
                run_stage3(args)
            elif stage == 4:
                run_stage4(args)
            elif stage == 5:
                run_stage5(args)

    print("\n✅ Pipeline complete.")


if __name__ == "__main__":
    main()