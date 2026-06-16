"""Stage 1 — Populate data/processed from data/raw.

Two things happen here:

  A. **Move stray Markdown** — any .md files sitting directly in data/raw are
     MOVED (not copied) into the mirrored data/processed location. These are
     source notes that don't need conversion, just relocating so later stages
     pick them up.

  B. **Convert PDFs** — PDFs are converted to Markdown with marker.

Conversion upgrades over a plain marker run:

1. **Formulas** — marker is run in its hybrid LLM mode (`use_llm=True`).
   This is the documented fix for the inline-math corruption you were seeing
   (`V ar`, `6=`, `**R**`, broken `<sup>` tags). marker's CV/OCR pass handles
   layout and block math; the LLM pass repairs inline math, tables, and forms.
   Pick the backend with --llm:
       gemini  → needs env GOOGLE_API_KEY  (default model gemini-2.0-flash)
       ollama  → local, needs an Ollama server (see --ollama-model / --ollama-url)
       none    → marker only (fast, but inline math quality drops)

2. **Illustrations** — drawn diagrams (neural-net graphs, arrow figures) that
   marker tends to mangle into garbled `$$\\begin{array}…$$` blocks are NOT
   discarded. A separate PyMuPDF pass detects the vector-drawing regions on
   each page, crops them to PNGs, and injects them back into the markdown at
   the right place. Anything marker silently dropped is appended per-page so
   no figure is lost.

Mirrors the source subdir structure:
  data/raw/deep_learning/foo.pdf  →  data/processed/deep_learning/foo.md
Images (marker figures + diagram crops) go in:
  data/processed/deep_learning/foo_images/

Usage (normally invoked by run.py, but runnable standalone):
    python scripts/01_pdf_to_md.py                       # all folders
    python scripts/01_pdf_to_md.py --folder deep_learning
    python scripts/01_pdf_to_md.py --llm ollama --ollama-model qwen2.5:7b
    python scripts/01_pdf_to_md.py --llm none            # no LLM repair
    python scripts/01_pdf_to_md.py --force               # re-convert existing .md
    python scripts/01_pdf_to_md.py --no-diagrams         # skip the PyMuPDF figure pass
    python scripts/01_pdf_to_md.py --no-zip              # don't build the zip at the end
"""

import argparse
import os
import re
import shutil
import zipfile
from pathlib import Path

_DEFAULT_RAW       = Path(__file__).parent.parent / "data" / "01_raw"
_DEFAULT_PROCESSED = Path(__file__).parent.parent / "data" / "02_standardized"
RAW_DIR       = _DEFAULT_RAW
PROCESSED_DIR = _DEFAULT_PROCESSED

# marker's --paginate_output emits "\n\n{PAGE_NUMBER}" + "-"*48 + "\n\n".
_PAGE_DELIM = re.compile(r"\n\n\d+" + "-" * 48 + r"\n\n")

# Detect a $$\begin{array}…\end{array}$$ block (marker's rendering of a drawn figure).
_ARRAY_RE = re.compile(r"\$\$\s*\\begin\{array\}.*?(?:\\end\{array\}\s*)?\$\$", re.DOTALL)
_ARROW_TOKENS = frozenset(
    "downarrow uparrow leftarrow rightarrow to nearrow searrow nwarrow "
    "swarrow mapsto longrightarrow longleftarrow cdots vdots ldots dots".split()
)


# ── filename normalisation ───────────────────────────────────────────────────

def normalize_filename(name: str) -> str:
    """Return a Kaggle-safe filename (alphanumeric, hyphens, underscores, dots only).

    Replaces '&' with 'and', collapses whitespace to '_', and strips every other
    character that Kaggle rejects (e.g. parentheses, commas, percent signs).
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


# ── marker setup ─────────────────────────────────────────────────────────────

def load_converter(llm: str, ollama_model: str, ollama_url: str):
    """Build a marker PdfConverter. `llm` is one of {gemini, ollama, none}."""
    try:
        from marker.config.parser import ConfigParser
        from marker.converters.pdf import PdfConverter
        from marker.models import create_model_dict
        from marker.output import text_from_rendered
    except ImportError:
        raise SystemExit("Missing dependency: pip install marker-pdf")

    use_llm = llm != "none"
    config = {
        "output_format": "markdown",
        "paginate_output": True,   # required so we can place diagrams per page
        "use_llm": use_llm,
    }

    if llm == "gemini":
        key = os.environ.get("GOOGLE_API_KEY") or os.environ.get("GEMINI_API_KEY")
        if not key:
            raise SystemExit("--llm gemini needs env GOOGLE_API_KEY (or GEMINI_API_KEY).")
        config["llm_service"] = "marker.services.gemini.GoogleGeminiService"
        config["gemini_api_key"] = key
    elif llm == "ollama":
        config["llm_service"] = "marker.services.ollama.OllamaService"
        config["ollama_base_url"] = ollama_url
        config["ollama_model"] = ollama_model

    print(f"Loading marker models (first run downloads ~2 GB)...  [llm={llm}]\n")
    config_parser = ConfigParser(config)
    converter = PdfConverter(
        config=config_parser.generate_config_dict(),
        artifact_dict=create_model_dict(),
        processor_list=config_parser.get_processors(),
        renderer=config_parser.get_renderer(),
        llm_service=config_parser.get_llm_service() if use_llm else None,
    )

    def convert_fn(pdf_path: Path):
        rendered = converter(str(pdf_path))
        text, _, images = text_from_rendered(rendered)
        return text, images

    return convert_fn


# ── diagram extraction (PyMuPDF) ─────────────────────────────────────────────

def extract_diagrams(pdf_path: Path, img_dir: Path, stem: str, dpi_scale: float = 3.0):
    """Crop vector-drawing clusters (diagrams) from each page to PNGs.

    Returns {page_index: [relative_image_path, ...]} ordered top-to-bottom.
    Filters out page borders and thin rules so we only keep real figures.
    """
    import fitz  # PyMuPDF (only needed when actually cropping diagrams)

    diagrams: dict[int, list[str]] = {}
    doc = fitz.open(str(pdf_path))
    matrix = fitz.Matrix(dpi_scale, dpi_scale)

    for pno, page in enumerate(doc):
        pw, ph = page.rect.width, page.rect.height
        page_area = pw * ph

        # cluster_drawings groups nearby vector paths into candidate figures.
        try:
            clusters = [fitz.Rect(c) for c in page.cluster_drawings()]
        except AttributeError:  # very old PyMuPDF: fall back to one union bbox
            rects = [fitz.Rect(d["rect"]) for d in page.get_drawings()]
            clusters = [_union(rects)] if rects else []

        kept = []
        for r in clusters:
            w, h = r.width, r.height
            if w < 25 or h < 25:                 # thin rule / underline / table line
                continue
            if (w * h) / page_area > 0.85:       # whole-page border, not a figure
                continue
            kept.append(r)
        kept.sort(key=lambda r: (round(r.y0, 1), r.x0))  # reading order

        for i, r in enumerate(kept):
            clip = r + (-6, -6, 6, 6)            # small pad
            clip &= page.rect                    # stay in bounds
            pix = page.get_pixmap(matrix=matrix, clip=clip)
            name = f"{stem}_p{pno}_d{i}.png"
            pix.save(str(img_dir / name))
            diagrams.setdefault(pno, []).append(f"{img_dir.name}/{name}")

    doc.close()
    return diagrams


def _union(rects):
    out = rects[0]
    for r in rects[1:]:
        out |= r
    return out


def _is_garbled_array(block: str) -> bool:
    """True if a $$array$$ block is mostly arrows (i.e. a drawn diagram, not a matrix)."""
    inner = re.sub(r"\$\$\s*\\begin\{array\}\{[^}]*\}", "", block)
    inner = re.sub(r"\\end\{array\}\s*\$\$", "", inner)
    tokens = [t.lstrip("\\") for t in re.split(r"[\s&]+", inner) if t.strip("\\")]
    if not tokens:
        return True
    return sum(1 for t in tokens if t in _ARROW_TOKENS) / len(tokens) > 0.5


def inject_diagrams(md_text: str, diagrams: dict[int, list[str]]) -> str:
    """Replace garbled-array blocks with the page's diagram crops, in order.

    Relies on segment ORDER (not the printed page number) to map markdown pages
    to PDF pages, so it's robust to marker's delimiter labelling. Real diagrams
    with no matching garbled block are appended at the end of their page.
    """
    segments = [s for s in _PAGE_DELIM.split(md_text) if s.strip() or s == ""]
    # _PAGE_DELIM.split keeps the inter-page text in order; drop pure-empty tails.
    segments = [s for s in segments if s.strip()]

    # If pagination markers weren't found (single segment) but we do have
    # diagrams, fall back to appending everything at the end so nothing is lost.
    if len(segments) <= 1 and diagrams:
        body = _replace_arrays_in_order(md_text, [p for pg in diagrams.values() for p in pg])
        return body

    out_pages = []
    for idx, seg in enumerate(segments):
        out_pages.append(_replace_arrays_in_order(seg, diagrams.get(idx, [])))
    return "\n\n".join(out_pages)


def _replace_arrays_in_order(page_md: str, imgs: list[str]) -> str:
    it = iter(imgs)

    def repl(m: re.Match) -> str:
        if _is_garbled_array(m.group()):
            nxt = next(it, None)
            return f"![diagram]({nxt})" if nxt else "*[diagram — see original PDF]*"
        return m.group()  # leave real matrices alone

    page_md = _ARRAY_RE.sub(repl, page_md)
    leftover = list(it)
    if leftover:
        page_md = page_md.rstrip() + "\n\n" + "\n\n".join(f"![diagram]({p})" for p in leftover)
    return page_md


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

    md_text, images = convert_fn(pdf_path)

    # 1) save marker's extracted figures and fix their links
    if images:
        img_dir.mkdir(parents=True, exist_ok=True)
        for img_name, img in images.items():
            img.save(str(img_dir / img_name))
            md_text = md_text.replace(f"]({img_name})", f"]({img_dir.name}/{img_name})")
        print(f"  figures     → {len(images)} from marker")

    # 2) crop drawn diagrams with PyMuPDF and inject them
    if do_diagrams:
        img_dir.mkdir(parents=True, exist_ok=True)
        diagrams = extract_diagrams(pdf_path, img_dir, out_path.stem)
        n = sum(len(v) for v in diagrams.values())
        if n:
            md_text = inject_diagrams(md_text, diagrams)
            print(f"  diagrams    → {n} cropped + injected")

    out_path.write_text(md_text, encoding="utf-8")
    print(f"  done        → {out_path.relative_to(Path(__file__).parent.parent)}")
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
    parser = argparse.ArgumentParser(description="Stage 1: move stray .md + convert PDFs (raw → processed).")
    parser.add_argument("--folder", default=None,
                        help="Only process this subfolder of data/raw (e.g. deep_learning). Default: all.")
    parser.add_argument("--force", action="store_true", help="Re-convert/overwrite existing outputs.")
    parser.add_argument("--llm", choices=["gemini", "ollama", "none"], default=None,
                        help="LLM backend for inline-math/table repair. Default: gemini if GOOGLE_API_KEY set, else none.")
    parser.add_argument("--ollama-model", default="qwen2.5:7b", help="Ollama model name (when --llm ollama).")
    parser.add_argument("--ollama-url", default="http://localhost:11434", help="Ollama server URL.")
    parser.add_argument("--no-diagrams", action="store_true", help="Skip the PyMuPDF diagram-extraction pass.")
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
        if args.llm is None:
            args.llm = "gemini" if (os.environ.get("GOOGLE_API_KEY") or os.environ.get("GEMINI_API_KEY")) else "none"
            if args.llm == "none":
                print("WARNING: no GOOGLE_API_KEY found and --llm not set → running marker WITHOUT LLM "
                      "repair. Inline math quality will be lower. Use --llm ollama for a local model.\n")

        convert_fn = load_converter(args.llm, args.ollama_model, args.ollama_url)
        print(f"Converting {len(pdfs)} PDF(s)...\n")
        for pdf in pdfs:
            convert(pdf, convert_fn, force=args.force, do_diagrams=not args.no_diagrams)
    else:
        print("No PDF files found in scope (markdown move, if any, still applied).")

    if not args.no_zip:
        print("\nCreating zip archive...")
        create_zip(args.folder)

    print("\nStage 1 done.")


if __name__ == "__main__":
    main()