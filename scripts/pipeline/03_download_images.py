"""Stage 3 — Download remote images referenced in the processed Markdown.

The .md files moved in from data/raw often reference images by remote URL
(http/https). This stage finds those URLs, downloads each image into a local
`<md_stem>_images/` folder next to the markdown, and rewrites the links in the
markdown to point at the local copy — so the dataset is self-contained/offline.

Images already converted from PDFs by stage 1 use local relative paths
(no http), so they are ignored here automatically.

Usage (normally invoked by run.py, but runnable standalone):
    python scripts/pipeline/03_download_images.py                    # all folders
    python scripts/pipeline/03_download_images.py --folder deep_learning
    python scripts/pipeline/03_download_images.py --force            # re-download existing files
"""

import argparse
import os
import re
from pathlib import Path
from urllib.parse import urlparse, unquote

try:
    import requests
except ImportError:
    raise SystemExit("Missing dependency: pip install requests")

_DEFAULT_PROCESSED = Path(__file__).parent.parent.parent / "data" / "02_standardized"
PROCESSED_DIR = _DEFAULT_PROCESSED

# ![alt](http...) and <img src="http...">
_MD_IMG_RE = re.compile(r'!\[.*?\]\((https?://.*?)\)')
_HTML_IMG_RE = re.compile(r'<img[^>]*?src=["\'](https?://.*?)["\']')


def extract_image_urls(content: str) -> list[str]:
    """Return unique remote (http/https) image URLs from markdown content."""
    urls = _MD_IMG_RE.findall(content)
    urls.extend(_HTML_IMG_RE.findall(content))
    return list(dict.fromkeys(urls))  # dedupe, preserve order


def derive_filename(url: str, idx: int) -> str:
    parsed = urlparse(url)
    filename = unquote(os.path.basename(parsed.path))
    if not filename or len(filename) > 100:
        ext = os.path.splitext(parsed.path)[1] or '.jpg'
        filename = f"image_{idx:03d}{ext}"
    return filename


def download_image(url: str, save_path: Path) -> bool:
    try:
        headers = {'User-Agent': 'Mozilla/5.0'}
        response = requests.get(url, headers=headers, stream=True, timeout=30)
        response.raise_for_status()
        with open(save_path, 'wb') as f:
            for chunk in response.iter_content(chunk_size=8192):
                f.write(chunk)
        print(f"    ✅ {save_path.name}")
        return True
    except Exception as e:
        print(f"    ❌ {url}: {e}")
        return False


def process_md(md_path: Path, force: bool) -> int:
    content = md_path.read_text(encoding='utf-8')
    urls = extract_image_urls(content)
    if not urls:
        return 0

    img_dir = md_path.parent / f"{md_path.stem}_images"
    img_dir.mkdir(parents=True, exist_ok=True)
    print(f"  {md_path.name}: {len(urls)} remote image(s) → {img_dir.name}/")

    url_to_local: dict[str, str] = {}
    used_names: set[str] = set()

    for i, url in enumerate(urls, 1):
        filename = derive_filename(url, i)
        # avoid clobbering distinct URLs that resolve to the same filename
        save_path = img_dir / filename
        if (filename in used_names or save_path.exists()) and url not in url_to_local:
            stem, suffix = save_path.stem, save_path.suffix
            candidate = img_dir / f"{stem}_{i}{suffix}"
            if not save_path.exists() or candidate.exists() or filename in used_names:
                save_path = candidate

        local_rel = f"{img_dir.name}/{save_path.name}"

        if save_path.exists() and not force:
            url_to_local[url] = local_rel
            used_names.add(save_path.name)
            print(f"    skip {save_path.name} (exists)")
            continue

        if download_image(url, save_path):
            url_to_local[url] = local_rel
            used_names.add(save_path.name)

    # rewrite links to local copies
    new_content = content
    for url, local in url_to_local.items():
        new_content = new_content.replace(f']({url})', f']({local})')
        new_content = new_content.replace(f'src="{url}"', f'src="{local}"')
        new_content = new_content.replace(f"src='{url}'", f"src='{local}'")
    if new_content != content:
        md_path.write_text(new_content, encoding='utf-8')
        print(f"    rewrote {len(url_to_local)} link(s) to local paths")

    return len(url_to_local)


def main() -> None:
    parser = argparse.ArgumentParser(description="Stage 3: download remote images and localise links.")
    parser.add_argument("--folder", default=None,
                        help="Only process this subfolder of data/processed (e.g. deep_learning). Default: all.")
    parser.add_argument("--force", action="store_true", help="Re-download images that already exist locally.")
    parser.add_argument("--processed-dir", default=None,
                        help="Override the processed directory (default: data/02_standardized).")
    args = parser.parse_args()

    global PROCESSED_DIR
    if args.processed_dir:
        PROCESSED_DIR = Path(args.processed_dir)

    scope = PROCESSED_DIR / args.folder if args.folder else PROCESSED_DIR
    if not scope.exists():
        raise SystemExit(f"Folder not found: {scope}")

    md_files = sorted(scope.rglob('*.md'))
    if not md_files:
        print(f'No Markdown files found under {scope}')
        return

    print(f'Scanning {len(md_files)} file(s) for remote images...\n')
    total = 0
    for f in md_files:
        total += process_md(f, force=args.force)

    print(f'\nStage 3 done. {total} image(s) downloaded/localised.')


if __name__ == '__main__':
    main()