"""Convert PDF files in data/raw to Markdown files in data/processed.

Uses marker-pdf which detects math regions and renders them as LaTeX
($...$ for inline, $$...$$ for block), preserving exam formulas correctly.

Mirrors the source subdirectory structure, e.g.:
  data/raw/deep_learning/foo.pdf  →  data/processed/deep_learning/foo.md

Images extracted from each PDF are saved under a sibling folder:
  data/processed/deep_learning/foo_images/

Usage:
    python scripts/pdf_to_md.py              # convert all PDFs
    python scripts/pdf_to_md.py --force      # re-convert even if .md already exists
"""

import argparse
from pathlib import Path

RAW_DIR = Path(__file__).parent.parent / "data" / "raw"
PROCESSED_DIR = Path(__file__).parent.parent / "data" / "processed"


def load_converter():
    try:
        from marker.converters.pdf import PdfConverter
        from marker.models import create_model_dict
        from marker.output import text_from_rendered
    except ImportError:
        raise SystemExit("Missing dependency: pip install marker-pdf")

    print("Loading marker models (first run downloads ~2 GB)...\n")
    artifact_dict = create_model_dict()

    def convert_fn(pdf_path: Path):
        """Return (markdown_text, images_dict) for a PDF."""
        converter = PdfConverter(artifact_dict=artifact_dict)
        rendered = converter(str(pdf_path))
        text, _, images = text_from_rendered(rendered)
        return text, images

    return convert_fn


def convert(pdf_path: Path, convert_fn, force: bool = False) -> Path:
    relative = pdf_path.relative_to(RAW_DIR)
    out_path = PROCESSED_DIR / relative.with_suffix(".md")

    if out_path.exists() and not force:
        print(f"  skip  {relative} (already converted, use --force to redo)")
        return out_path

    print(f"  converting  {relative} ...")
    out_path.parent.mkdir(parents=True, exist_ok=True)

    md_text, images = convert_fn(pdf_path)

    # Save extracted images next to the .md file and fix in-text references
    if images:
        img_dir = out_path.parent / (out_path.stem + "_images")
        img_dir.mkdir(parents=True, exist_ok=True)
        img_folder = img_dir.name  # relative folder name used in markdown links
        for img_name, img in images.items():
            img.save(str(img_dir / img_name))
            # marker writes bare filenames like ![](_page_2_Figure_10.jpeg);
            # rewrite to the subfolder path so links resolve correctly.
            md_text = md_text.replace(f"]({img_name})", f"]({img_folder}/{img_name})")
        print(f"  images      → {img_dir.relative_to(Path(__file__).parent.parent)}/ ({len(images)} file(s))")

    out_path.write_text(md_text, encoding="utf-8")
    print(f"  done        → {out_path.relative_to(Path(__file__).parent.parent)}")
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Convert PDFs in data/raw to Markdown in data/processed.")
    parser.add_argument("--force", action="store_true", help="Re-convert files that already have a .md output.")
    args = parser.parse_args()

    pdfs = sorted(RAW_DIR.rglob("*.pdf"))
    if not pdfs:
        print("No PDF files found under data/raw/")
        return

    convert_fn = load_converter()

    print(f"Converting {len(pdfs)} PDF(s)...\n")
    for pdf in pdfs:
        convert(pdf, convert_fn, force=args.force)

    print("\nDone.")


if __name__ == "__main__":
    main()
