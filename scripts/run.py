"""Pipeline runner — one command for the whole PDF/MD → curated dataset flow.

Three pipeline stages, each processing one data directory into the next:

    Stage 1  01_pdf_to_md.py + 02_postprocess_md.py + 03_download_images.py
             01_raw → 02_standardized
    Stage 2  04_build_qa_dataset.ipynb
             02_standardized → 03_aggregated
    Stage 3  05_clean_split.py
             03_aggregated → 04_curated

Usage:
    python scripts/run.py                          # interactive stage + folder picker
    python scripts/run.py --stages 1               # stage 1 only
    python scripts/run.py --stages 1 3             # stages 1 and 3
    python scripts/run.py --stages all             # all stages
    python scripts/run.py --stages 1 --folder deep_learning --llm ollama --force

Common flags:
    --stages N [N ...]      which stages to run (1, 2, 3, or "all"); skips the menu
    --folder NAME           stage 1: process this subfolder only (skips folder menu)
    --all                   stage 1: process all subfolders
    --force                 re-do existing outputs / re-download images
    --llm {gemini,ollama,none}   stage 1: LLM backend for math repair
    --ollama-model MODEL    stage 1: Ollama model (when --llm ollama)
    --no-diagrams           stage 1: skip the PyMuPDF figure crop
    --no-images             stage 1: skip the remote-image download
    --no-zip                stage 1: don't build the intermediate zip
    --keep-rejected         stage 3: also write rejected.json
"""

import argparse
import subprocess
import sys
import zipfile
from pathlib import Path

SCRIPTS_DIR = Path(__file__).parent
ROOT = SCRIPTS_DIR.parent

RAW_DIR        = ROOT / "data" / "01_raw"
PROCESSED_DIR  = ROOT / "data" / "02_standardized"
AGGREGATED_DIR = ROOT / "data" / "03_aggregated"
CURATED_DIR    = ROOT / "data" / "04_curated"

# Stage 1 sub-scripts (run in order)
_S1_PDF    = SCRIPTS_DIR / "01_pdf_to_md.py"
_S1_POST   = SCRIPTS_DIR / "02_postprocess_md.py"
_S1_IMAGES = SCRIPTS_DIR / "03_download_images.py"

# Stage 2 & 3
STAGE2_NOTEBOOK = SCRIPTS_DIR / "04_build_qa_dataset.ipynb"
STAGE3_SCRIPT   = SCRIPTS_DIR / "05_clean_split.py"

QA_JSON = AGGREGATED_DIR / "dataset_qa_all.json"

STAGE_LABELS = {
    1: ("Standardize",      "01_raw → 02_standardized"),
    2: ("Build Q&A dataset","02_standardized → 03_aggregated"),
    3: ("Clean & split",    "03_aggregated → 04_curated"),
}


# ---------------------------------------------------------------------------
# Interactive menus
# ---------------------------------------------------------------------------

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


def list_folders() -> list[str]:
    folders: set[str] = set()
    for base in (RAW_DIR, PROCESSED_DIR):
        if base.exists():
            folders.update(p.name for p in base.iterdir() if p.is_dir())
    return sorted(folders)


def choose_folder() -> str | None:
    """Interactive menu. Returns folder name, or None for ALL."""
    folders = list_folders()
    if not folders:
        sys.exit(f"No subfolders found under {RAW_DIR} or {PROCESSED_DIR}.")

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


def run_stage1(folder: str | None, args: argparse.Namespace) -> None:
    _header(f"Stage 1 — Standardize  ({folder or 'ALL folders'})")

    base_folder_flag = ["--folder", folder] if folder else []

    # 01 pdf → md
    cmd1 = [sys.executable, str(_S1_PDF)] + base_folder_flag + ["--no-zip"]
    if args.force:
        cmd1.append("--force")
    if args.no_diagrams:
        cmd1.append("--no-diagrams")
    if args.llm:
        cmd1 += ["--llm", args.llm]
    if args.ollama_model:
        cmd1 += ["--ollama-model", args.ollama_model]
    print(f"\n  ▷  {_S1_PDF.name}  {' '.join(cmd1[3:])}")
    _run(cmd1)

    # 02 postprocess
    cmd2 = [sys.executable, str(_S1_POST)] + base_folder_flag
    print(f"\n  ▷  {_S1_POST.name}  {' '.join(cmd2[3:])}")
    _run(cmd2)

    # 03 images
    if not args.no_images:
        cmd3 = [sys.executable, str(_S1_IMAGES)] + base_folder_flag
        if args.force:
            cmd3.append("--force")
        print(f"\n  ▷  {_S1_IMAGES.name}  {' '.join(cmd3[3:])}")
        _run(cmd3)

    if not args.no_zip:
        _create_zip(folder)


def run_stage2() -> None:
    _header("Stage 2 — Build Q&A dataset  (02_standardized → 03_aggregated)")
    AGGREGATED_DIR.mkdir(parents=True, exist_ok=True)
    cmd = [
        sys.executable, "-m", "jupyter", "nbconvert",
        "--to", "notebook",
        "--execute",
        "--inplace",
        "--ExecutePreprocessor.timeout=600",
        str(STAGE2_NOTEBOOK),
    ]
    _run(cmd, cwd=SCRIPTS_DIR)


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


def _create_zip(folder: str | None) -> None:
    scope = PROCESSED_DIR / folder if folder else PROCESSED_DIR
    zip_name = f"processed_md_{folder}.zip" if folder else "processed_md.zip"
    zip_path = PROCESSED_DIR.parent / zip_name
    if zip_path.exists():
        zip_path.unlink()
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for md in scope.rglob("*.md"):
            zf.write(md, md.relative_to(PROCESSED_DIR))
    print(f"\n  Created zip: {zip_path}")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    ap = argparse.ArgumentParser(description="Run the full PDF/MD → curated dataset pipeline.")
    ap.add_argument("--stages", nargs="+", metavar="N",
                    help='Stages to run: 1, 2, 3, or "all". Skips the interactive menu.')
    # Stage 1 options
    ap.add_argument("--folder", default=None, help="Stage 1: process this subfolder (skips folder prompt).")
    ap.add_argument("--all", action="store_true", help="Stage 1: process all subfolders.")
    ap.add_argument("--force", action="store_true", help="Re-do existing outputs / re-download images.")
    ap.add_argument("--llm", choices=["gemini", "ollama", "none"], default=None,
                    help="Stage 1: LLM backend for math repair.")
    ap.add_argument("--ollama-model", default=None, help="Stage 1: Ollama model (when --llm ollama).")
    ap.add_argument("--no-diagrams", action="store_true", help="Stage 1: skip PyMuPDF figure crop.")
    ap.add_argument("--no-images", action="store_true", help="Stage 1: skip remote-image download.")
    ap.add_argument("--no-zip", action="store_true", help="Stage 1: skip the intermediate zip.")
    # Stage 3 options
    ap.add_argument("--keep-rejected", action="store_true", help="Stage 3: also write rejected.json.")
    args = ap.parse_args()

    # Resolve which stages to run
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
                    ap.error(f"Unknown stage '{s}'. Valid values: 1, 2, 3, all.")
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
            folder = choose_folder()

    # Run selected stages
    for stage in stages:
        if stage == 1:
            run_stage1(folder, args)
        elif stage == 2:
            run_stage2()
        elif stage == 3:
            run_stage3(args)

    print("\n✅ Pipeline complete.")


if __name__ == "__main__":
    main()
