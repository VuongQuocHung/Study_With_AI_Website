"""Pipeline runner — one command for the whole PDF/MD → dataset flow.

Prompts you to pick ONE folder (e.g. deep_learning) instead of processing the
entire dataset, then runs the three stages in order:

    1. 01_pdf_to_md.py     move stray .md from raw → processed, convert PDFs
    2. 02_postprocess_md.py fix marker artifacts (code blocks, inline math)
    3. 03_download_images.py download remote images and localise links

...and finally zips the processed markdown for that folder.

Usage:
    python scripts/run.py                         # interactive folder picker
    python scripts/run.py --folder deep_learning  # skip the prompt
    python scripts/run.py --all                   # process every folder
    python scripts/run.py --llm ollama --force    # flags passed to stage 1

Common flags:
    --folder NAME    process this subfolder (skips the menu)
    --all            process all folders (skips the menu)
    --force          re-do existing outputs / re-download images
    --llm {gemini,ollama,none}   LLM backend for math repair (stage 1)
    --no-diagrams    skip the PyMuPDF figure crop (stage 1)
    --no-images      skip the remote-image download (stage 3)
    --no-zip         don't build the final zip
"""

import argparse
import subprocess
import sys
import zipfile
from pathlib import Path

SCRIPTS_DIR = Path(__file__).parent
ROOT = SCRIPTS_DIR.parent
RAW_DIR = ROOT / "data" / "01_raw"
PROCESSED_DIR = ROOT / "data" / "02_standardized"

STAGE1 = SCRIPTS_DIR / "01_pdf_to_md.py"
STAGE2 = SCRIPTS_DIR / "02_postprocess_md.py"
STAGE3 = SCRIPTS_DIR / "03_download_images.py"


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

    while True:
        choice = input("\nEnter number: ").strip()
        if choice.isdigit():
            n = int(choice)
            if 1 <= n <= len(folders):
                return folders[n - 1]
            if n == all_opt:
                return None
        print("Invalid choice — type one of the numbers above.")


def run_stage(script: Path, folder: str | None, extra: list[str] | None = None) -> None:
    cmd = [sys.executable, str(script)]
    if folder:
        cmd += ["--folder", folder]
    if extra:
        cmd += extra
    print(f"\n{'=' * 64}\n▶  {script.name}  {' '.join(cmd[3:])}\n{'=' * 64}")
    result = subprocess.run(cmd)
    if result.returncode != 0:
        sys.exit(f"\n✗ {script.name} failed (exit {result.returncode}). Pipeline stopped.")


def create_zip(folder: str | None) -> None:
    scope = PROCESSED_DIR / folder if folder else PROCESSED_DIR
    zip_name = f"processed_md_{folder}.zip" if folder else "processed_md.zip"
    zip_path = PROCESSED_DIR.parent / zip_name
    if zip_path.exists():
        zip_path.unlink()
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for md in scope.rglob("*.md"):
            zf.write(md, md.relative_to(PROCESSED_DIR))
    print(f"\nCreated zip: {zip_path}")


def main() -> None:
    ap = argparse.ArgumentParser(description="Run the full PDF/MD → dataset pipeline for one folder.")
    ap.add_argument("--folder", default=None, help="Process this subfolder (skips the prompt).")
    ap.add_argument("--all", action="store_true", help="Process all folders (skips the prompt).")
    ap.add_argument("--force", action="store_true", help="Re-do existing outputs / re-download images.")
    ap.add_argument("--llm", choices=["gemini", "ollama", "none"], default=None, help="LLM backend (stage 1).")
    ap.add_argument("--ollama-model", default=None, help="Ollama model (stage 1, when --llm ollama).")
    ap.add_argument("--no-diagrams", action="store_true", help="Skip the PyMuPDF figure pass (stage 1).")
    ap.add_argument("--no-images", action="store_true", help="Skip the remote-image download (stage 3).")
    ap.add_argument("--no-zip", action="store_true", help="Skip the final zip.")
    args = ap.parse_args()

    if args.all:
        folder = None
    elif args.folder:
        folder = args.folder
    else:
        folder = choose_folder()

    print(f"\n→ Target: {folder or 'ALL folders'}")

    # Stage 1 — convert (zip is deferred to the very end so it includes
    # stage 2/3 changes), pass through the relevant flags.
    extra1 = ["--no-zip"]
    if args.force:
        extra1.append("--force")
    if args.no_diagrams:
        extra1.append("--no-diagrams")
    if args.llm:
        extra1 += ["--llm", args.llm]
    if args.ollama_model:
        extra1 += ["--ollama-model", args.ollama_model]
    run_stage(STAGE1, folder, extra1)

    # Stage 2 — postprocess
    run_stage(STAGE2, folder)

    # Stage 3 — images
    if not args.no_images:
        run_stage(STAGE3, folder, ["--force"] if args.force else None)

    # Final zip (after all edits)
    if not args.no_zip:
        create_zip(folder)

    print("\n✅ Pipeline complete.")


if __name__ == "__main__":
    main()