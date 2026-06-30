"""Stage 1 — Populate data/processed from data/raw.

Two things happen here:

  A. **Move stray Markdown** — any .md files sitting directly in data/raw are
     MOVED (not copied) into the mirrored data/processed location. These are
     source notes that don't need conversion, just relocating so later stages
     pick them up.

  B. **Convert PDFs** — PDFs are converted to Markdown with MinerU (magic-pdf).

Why MinerU instead of marker-pdf:
  MinerU ships dedicated Math Formula Detection (MFD) and Math Formula
  Recognition (MFR) models trained specifically on academic documents. It
  outputs clean LaTeX ($…$ / $$…$$) without the inline-math corruption
  (broken `<sup>` tags, `V ar`, `6=`, bold **R**) that marker-pdf produces.
  It also handles multi-column layout, tables, and figure captions correctly.

Parse method is auto-detected (text-layer vs OCR) but can be forced with
--parse-method ocr|txt.

First-time setup:
    pip install 'magic-pdf[full]'
    mineru-models-download        # downloads ~7 GB of layout/OCR/formula models

PyMuPDF diagram supplement (opt-in, --diagrams):
  Any vector-drawing clusters found by PyMuPDF that are NOT already referenced
  in MinerU's output are appended at the end of the document so no hand-drawn
  figure is silently dropped.

Mirrors the source subdir structure:
  data/raw/deep_learning/foo.pdf  →  data/processed/deep_learning/foo.md
Images go in:
  data/processed/deep_learning/foo_images/

Usage (normally invoked by run.py, but runnable standalone):
    python scripts/pipeline/01_pdf_to_md.py                         # all folders
    python scripts/pipeline/01_pdf_to_md.py --folder deep_learning
    python scripts/pipeline/01_pdf_to_md.py --parse-method ocr      # force OCR (scanned PDF)
    python scripts/pipeline/01_pdf_to_md.py --parse-method txt      # force text-layer (digital PDF)
    python scripts/pipeline/01_pdf_to_md.py --force                 # re-convert existing .md
    python scripts/pipeline/01_pdf_to_md.py --diagrams              # append PyMuPDF diagram crops
    python scripts/pipeline/01_pdf_to_md.py --no-zip                # don't build the zip at the end
"""

import argparse
import os
import re
import shutil
import zipfile
from pathlib import Path

from dotenv import load_dotenv
load_dotenv()

_DEFAULT_RAW       = Path(__file__).parent.parent.parent / "data" / "01_raw"
_DEFAULT_PROCESSED = Path(__file__).parent.parent.parent / "data" / "02_standardized"
RAW_DIR       = _DEFAULT_RAW
PROCESSED_DIR = _DEFAULT_PROCESSED


# ── filename normalisation ───────────────────────────────────────────────────

def normalize_filename(name: str) -> str:
    """Return a filesystem-safe filename (alphanumeric, hyphens, underscores, dots only).

    Replaces '&' with 'and', collapses whitespace to '_', and strips every other
    character that can trip up tooling (e.g. parentheses, commas, percent signs).
    """
    stem, _, ext = name.rpartition(".")
    if not stem:          # name had no dot — treat the whole thing as the stem
        stem, ext = name, ""
    else:
        ext = "." + ext

    stem = stem.replace("&", "and")
    stem = re.sub(r"\s+", "_", stem)               # spaces → underscore
    stem = re.sub(r"[^a-zA-Z0-9_\-]", "", stem)   # drop everything else unsafe
    stem = re.sub(r"[_\-]{2,}", "_", stem)         # collapse repeated separators
    stem = stem.strip("_-")
    return stem + ext


# ── stray-markdown move ──────────────────────────────────────────────────────

def move_markdown(raw_scope: Path, force: bool) -> int:
    """Move .md files found under data/raw into the mirrored data/processed path."""
    moved = 0
    for md in sorted(raw_scope.rglob("*.md")):
        rel = md.relative_to(RAW_DIR)
        dest = PROCESSED_DIR / rel.parent / normalize_filename(rel.name)
        if dest.exists() and not force:
            print(f"  skip move   {rel} (already in processed, use --force to overwrite)")
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(md), str(dest))
        moved += 1
        print(f"  moved       {rel}  →  processed/{rel}")
    return moved


# ── MinerU converter ─────────────────────────────────────────────────────────

_MINERU_CONFIG_PATH = Path.home() / "magic-pdf.json"
_MINERU_MODELS_DIR  = Path.home() / "models" / "MinerU"

_MINERU_DEFAULT_CONFIG = {
    "bucket_info": {},
    "models-dir": str(_MINERU_MODELS_DIR),
    "device-mode": "auto",
    "layout-config": {"model": "layoutlmv3"},
    "formula-config": {
        "mfd_model": "yolo_v8_mfd",
        "mfr_model": "unimernet_small",
        "enable": True,
    },
    "table-config": {
        "model": "rapid_table",
        "enable": True,
        "max_time": 400,
    },
}


def _ensure_mineru_config() -> None:
    """Create ~/magic-pdf.json with default settings if it doesn't exist."""
    import json

    if _MINERU_CONFIG_PATH.exists():
        return

    _MINERU_MODELS_DIR.mkdir(parents=True, exist_ok=True)
    _MINERU_CONFIG_PATH.write_text(
        json.dumps(_MINERU_DEFAULT_CONFIG, indent=4), encoding="utf-8"
    )
    print(
        f"Created MinerU config: {_MINERU_CONFIG_PATH}\n"
        f"Models directory set to: {_MINERU_MODELS_DIR}\n"
        f"\nNOTE: Models are not yet downloaded. Run once before converting:\n"
        f"  mineru-models-download\n"
    )


def load_mineru_converter(parse_method: str = "auto"):
    """Build a MinerU (magic-pdf) PDF → Markdown converter.

    parse_method:
      "auto" — MinerU classifies each document and picks the right method.
      "ocr"  — force OCR on every page (use for scanned/image-only PDFs).
      "txt"  — force text-layer extraction (use for digitally-created PDFs).

    Returns convert_fn(pdf_path, img_dir) -> (md_text, {}).
    MinerU writes extracted images directly to img_dir; the returned dict is
    always empty (kept for interface compatibility).
    """
    _ensure_mineru_config()

    try:
        from magic_pdf.data.data_reader_writer import FileBasedDataWriter, FileBasedDataReader
        from magic_pdf.data.dataset import PymuDocDataset
        from magic_pdf.model.doc_analyze_by_custom_model import doc_analyze
        from magic_pdf.config.enums import SupportedPdfParseMethod
    except ImportError:
        raise SystemExit(
            "Missing dependency: pip install 'magic-pdf[full]'\n"
            "Then download models once:  mineru-models-download"
        )

    _forced: SupportedPdfParseMethod | None = {
        "ocr": SupportedPdfParseMethod.OCR,
        "txt": SupportedPdfParseMethod.TXT,
    }.get(parse_method)

    print(f"MinerU converter ready  [parse_method={parse_method}]\n")

    def convert_fn(pdf_path: Path, img_dir: Path) -> tuple[str, dict]:
        reader = FileBasedDataReader("")
        pdf_bytes = reader.read(str(pdf_path))

        img_dir.mkdir(parents=True, exist_ok=True)
        image_writer = FileBasedDataWriter(str(img_dir))

        ds = PymuDocDataset(pdf_bytes)
        method = _forced if _forced is not None else ds.classify()

        if method == SupportedPdfParseMethod.OCR:
            infer_result = ds.apply(doc_analyze, ocr=True)
            pipe_result = infer_result.pipe_ocr_mode(image_writer)
        else:
            infer_result = ds.apply(doc_analyze, ocr=False)
            pipe_result = infer_result.pipe_txt_mode(image_writer)

        md_content = pipe_result.get_markdown(img_dir.name)
        return md_content, {}

    return convert_fn


# ── PyMuPDF supplementary diagram extraction ─────────────────────────────────

def extract_diagrams(pdf_path: Path, img_dir: Path, stem: str, dpi_scale: float = 3.0):
    """Crop vector-drawing clusters (diagrams) from each page to PNGs.

    Returns a flat list of relative image paths ordered by reading position.
    Filters out page borders and thin rules so only real figures are kept.
    """
    import fitz  # PyMuPDF (only needed when --diagrams is active)

    paths: list[str] = []
    doc = fitz.open(str(pdf_path))
    matrix = fitz.Matrix(dpi_scale, dpi_scale)

    for pno, page in enumerate(doc):
        pw, ph = page.rect.width, page.rect.height
        page_area = pw * ph

        try:
            clusters = [fitz.Rect(c) for c in page.cluster_drawings()]
        except AttributeError:  # very old PyMuPDF: fall back to one union bbox
            rects = [fitz.Rect(d["rect"]) for d in page.get_drawings()]
            clusters = [_union(rects)] if rects else []

        for r in sorted(clusters, key=lambda r: (round(r.y0, 1), r.x0)):
            w, h = r.width, r.height
            if w < 25 or h < 25:               # thin rule / underline / table line
                continue
            if (w * h) / page_area > 0.85:     # whole-page border, not a figure
                continue
            clip = (r + (-6, -6, 6, 6)) & page.rect
            pix = page.get_pixmap(matrix=matrix, clip=clip)
            name = f"{stem}_p{pno}_d{len(paths)}.png"
            pix.save(str(img_dir / name))
            paths.append(f"{img_dir.name}/{name}")

    doc.close()
    return paths


def _union(rects):
    out = rects[0]
    for r in rects[1:]:
        out |= r
    return out


# ── orchestration ────────────────────────────────────────────────────────────

def convert(pdf_path: Path, convert_fn, force: bool, do_diagrams: bool) -> Path:
    relative = pdf_path.relative_to(RAW_DIR)
    safe_stem = normalize_filename(relative.stem)
    out_path = PROCESSED_DIR / relative.parent / (safe_stem + ".md")

    if out_path.exists() and not force:
        print(f"  skip  {relative} (already converted, use --force to redo)")
        return out_path

    print(f"  converting  {relative} ...")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img_dir = out_path.parent / (out_path.stem + "_images")

    md_text, _ = convert_fn(pdf_path, img_dir)

    n_imgs = (
        len(list(img_dir.glob("*.png"))) + len(list(img_dir.glob("*.jpg")))
        if img_dir.exists() else 0
    )
    if n_imgs:
        print(f"  figures     → {n_imgs} from MinerU")

    # Append any PyMuPDF-cropped diagrams not already referenced in MinerU output
    if do_diagrams:
        img_dir.mkdir(parents=True, exist_ok=True)
        diagram_paths = extract_diagrams(pdf_path, img_dir, out_path.stem)
        new_imgs = [p for p in diagram_paths if p not in md_text]
        if new_imgs:
            md_text = md_text.rstrip() + "\n\n" + "\n\n".join(
                f"![diagram]({p})" for p in new_imgs
            )
        print(f"  diagrams    → {len(diagram_paths)} extracted, {len(new_imgs)} appended")

    out_path.write_text(md_text, encoding="utf-8")
    print(f"  done        → {out_path.relative_to(Path(__file__).parent.parent.parent)}")
    return out_path


def create_zip(folder: str | None) -> None:
    scope = PROCESSED_DIR / folder if folder else PROCESSED_DIR
    zip_name = f"processed_md_{folder}.zip" if folder else "processed_md.zip"
    zip_path = PROCESSED_DIR.parent / zip_name
    if zip_path.exists():
        zip_path.unlink()
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zipf:
        for md_file in scope.rglob("*.md"):
            zipf.write(md_file, md_file.relative_to(PROCESSED_DIR))
    print(f"Created zip: {zip_path}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Stage 1: move stray .md + convert PDFs to Markdown with MinerU."
    )
    parser.add_argument("--folder", default=None,
                        help="Only process this subfolder of data/raw (e.g. deep_learning). Default: all.")
    parser.add_argument("--force", action="store_true", help="Re-convert/overwrite existing outputs.")
    parser.add_argument("--parse-method", choices=["auto", "ocr", "txt"], default="auto",
                        help="MinerU parse mode: auto (default), ocr (scanned PDF), txt (digital PDF).")
    parser.add_argument("--diagrams", action="store_true",
                        help="Append PyMuPDF-cropped vector diagrams not already present in MinerU output.")
    parser.add_argument("--no-zip", action="store_true", help="Don't build the processed_md zip at the end.")
    parser.add_argument("--raw-dir", default=None,
                        help="Override the raw input directory (default: data/01_raw).")
    parser.add_argument("--processed-dir", default=None,
                        help="Override the processed output directory (default: data/02_standardized).")
    args = parser.parse_args()

    global RAW_DIR, PROCESSED_DIR
    if args.raw_dir:
        RAW_DIR = Path(args.raw_dir)
    if args.processed_dir:
        PROCESSED_DIR = Path(args.processed_dir)

    raw_scope = RAW_DIR / args.folder if args.folder else RAW_DIR
    if not raw_scope.exists():
        raise SystemExit(f"Folder not found: {raw_scope}")

    # A. move stray markdown out of raw
    moved = move_markdown(raw_scope, force=args.force)
    print(f"Moved {moved} markdown file(s) from raw → processed.\n")

    # B. convert PDFs
    pdfs = sorted(raw_scope.rglob("*.pdf"))
    if pdfs:
        convert_fn = load_mineru_converter(args.parse_method)
        print(f"Converting {len(pdfs)} PDF(s)...\n")
        for pdf in pdfs:
            convert(pdf, convert_fn, force=args.force, do_diagrams=args.diagrams)
    else:
        print("No PDF files found in scope (markdown move, if any, still applied).")

    if not args.no_zip:
        print("\nCreating zip archive...")
        create_zip(args.folder)

    print("\nStage 1 done.")


if __name__ == "__main__":
    main()
