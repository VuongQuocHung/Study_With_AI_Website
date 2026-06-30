"""Stage 0 — Interactively search MIT OpenCourseWare and download course PDFs.

Workflow:
    1. Keyword search via MIT Learn's public search API (the same API
       ocw.mit.edu/search/ calls client-side — see note below).
    2. User picks a course from the numbered results.
    3. The course page's left sidebar ("course-nav") is scraped dynamically
       to discover whatever resource sections that course actually has
       (section names/URLs vary a lot: "pages/lecture-notes/",
       "lists/lecture-notes/", "pages/exams/", "pages/assignments/", ...).
    4. User picks which of the discovered sections to download. Each PDF is
       routed by section category:
           documents (lecture notes, readings, study materials, recitations)
               -> data/documents/01_raw/<course_slug>/
           exams (exams, quizzes, assignments, problem sets, practice problems)
               -> data/exams/01_raw/<course_slug>/
       Sections that don't match either category (Syllabus, Calendar,
       Video Lectures, Resource Index, ...) are not offered for download.

API note: the brief asked for MIT OCW's "Algolia" search endpoint, but OCW
dropped Algolia years ago. Its current search page calls
https://api.learn.mit.edu/api/v1/learning_resources_search/ (verified by
inspecting the JS bundle MIT OCW itself loads), so that's the real endpoint
used here instead of a fabricated/non-resolving Algolia host.

Usage:
    python scripts/pipeline/00_scrape_mit_ocw.py                  # fully interactive
    python scripts/pipeline/00_scrape_mit_ocw.py --keyword "deep learning" --force
"""

import argparse
import re
import sys
import time
from pathlib import Path
from urllib.parse import urljoin, urlparse

try:
    import requests
    from bs4 import BeautifulSoup
    from tqdm import tqdm
except ImportError as exc:
    raise SystemExit(f"Missing dependency: {exc.name}. Run: pip install -r requirements.txt")

OCW_BASE = "https://ocw.mit.edu"
SEARCH_API = "https://api.learn.mit.edu/api/v1/learning_resources_search/"
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; OCW-Dataset-Scraper/1.0; educational use)"}
REQUEST_DELAY = 0.5  # politeness delay between page/API requests, seconds

ROOT = Path(__file__).parent.parent.parent   # scripts/pipeline/ → repo root
DOCS_RAW_DIR = ROOT / "data" / "documents" / "01_raw"
EXAMS_RAW_DIR = ROOT / "data" / "exams" / "01_raw"

# Section-name keywords -> destination category. Checked in this order, so
# "exam"-ish keywords win over the more generic doc-ish ones.
EXAM_KEYWORDS = ["exam", "quiz", "assignment", "homework", "problem set",
                  "practice problem", "exercise", "pset"]
DOC_KEYWORDS = ["lecture note", "reading", "study material", "recitation",
                "tutorial", "lab note", "course note"]


# ---------------------------------------------------------------------------
# Search
# ---------------------------------------------------------------------------

def search_courses(session: requests.Session, keyword: str, limit: int = 15) -> list[dict]:
    """Query MIT Learn's search API for OCW courses matching keyword."""
    params = {"q": keyword, "platform": "ocw", "resource_type": "course", "limit": limit}
    try:
        resp = session.get(SEARCH_API, params=params, headers=HEADERS, timeout=20)
        resp.raise_for_status()
    except requests.RequestException as e:
        print(f"✗ Search request failed: {e}")
        return []

    results = resp.json().get("results", [])
    courses = []
    for r in results:
        url = r.get("url")
        if not url:
            continue
        depts = ", ".join(d["name"] for d in r.get("departments", []) if d.get("name"))
        courses.append({"title": r.get("title", "Untitled"), "url": url, "departments": depts})
    return courses


def is_ocw_course_url(text: str) -> bool:
    return text.startswith("http") and "ocw.mit.edu/courses/" in text


def course_from_url(session: requests.Session, url: str) -> dict | None:
    """Build a course dict directly from a pasted OCW course URL (bypasses search)."""
    soup = get_soup(session, url)
    if soup is None:
        return None
    h1 = soup.find("h1")
    title = h1.get_text(strip=True) if h1 else course_slug(url)
    return {"title": title, "url": url, "departments": ""}


def choose_course(session: requests.Session, courses: list[dict]) -> dict | None:
    print(f"\nFound {len(courses)} course(s):\n")
    for i, c in enumerate(courses, 1):
        suffix = f"  ({c['departments']})" if c["departments"] else ""
        print(f"  {i}. {c['title']}{suffix}")
    print(f"  0. Cancel")

    prompt = ("\nDon't see your course? Paste its OCW URL directly, "
               "or select a number: ")
    while True:
        choice = input(prompt).strip()
        prompt = "Invalid — enter one of the numbers above, or paste a full OCW course URL: "
        if is_ocw_course_url(choice):
            course = course_from_url(session, choice)
            if course:
                return course
            print("  ✗ Couldn't load that URL, try again.")
            continue
        if choice.isdigit():
            n = int(choice)
            if n == 0:
                return None
            if 1 <= n <= len(courses):
                return courses[n - 1]


# ---------------------------------------------------------------------------
# Sidebar parsing (Requirement 3 — dynamic, no hardcoded section paths)
# ---------------------------------------------------------------------------

def classify_section(name: str) -> str | None:
    """Map a sidebar section name to 'exams', 'documents', or None (skip)."""
    lname = name.lower()
    if any(k in lname for k in EXAM_KEYWORDS):
        return "exams"
    if any(k in lname for k in DOC_KEYWORDS):
        return "documents"
    return None


def get_soup(session: requests.Session, url: str) -> BeautifulSoup | None:
    try:
        resp = session.get(url, headers=HEADERS, timeout=20)
        resp.raise_for_status()
    except requests.RequestException as e:
        print(f"  ✗ Failed to fetch {url}: {e}")
        return None
    return BeautifulSoup(resp.text, "html.parser")


def parse_course_sections(session: requests.Session, course_url: str) -> list[dict]:
    """Scrape the course page's sidebar nav for resource sections."""
    soup = get_soup(session, course_url)
    if soup is None:
        return []

    nav = soup.find("nav", class_="course-nav")
    if nav is None:
        return []

    seen_hrefs: set[str] = set()
    sections: list[dict] = []
    for a in nav.find_all("a", href=True):
        href = urljoin(course_url, a["href"])
        if href in seen_hrefs:
            continue
        seen_hrefs.add(href)
        name = a.get_text(strip=True)
        if not name:
            continue
        category = classify_section(name)
        if category:
            sections.append({"name": name, "url": href, "category": category})
    return sections


# A "sol"-family marker (sol / sols / soln / solns / solution / solutions) that
# is *not* glued onto a preceding letter — so it fires on ps1sols.pdf, ps1_sol.pdf
# and exam-solutions.pdf, but not on resolution.pdf or console.pdf.
_SOLUTION_RE = re.compile(r"(?:^|[^a-z])sol(?:utions?|ns?|s)?(?:[^a-z]|$)")


def _is_solution_pdf(url: str) -> bool:
    """True if a PDF filename looks like an answer key rather than the exam
    itself (e.g. ..._ps1sols.pdf, ..._sol.pdf, ..._solutions.pdf)."""
    name = Path(urlparse(url).path).name.lower()
    if _SOLUTION_RE.search(name):
        return True
    # The whole word "solution(s)" can also be glued straight after a letter
    # (examsolutions.pdf); accept it but don't trip on (re|dis)solution.
    return "solution" in name and "resolution" not in name and "dissolution" not in name


def expand_exam_sections(session: requests.Session, sections: list[dict]) -> list[dict]:
    """Split each exam-category section into separate 'questions' and
    'solutions' choices when the section page contains both.

    OCW lists an exam and its answer key on the same section page, so the
    split is decided per-PDF by filename. We fetch the PDFs here (once) and
    cache them on the returned section dicts under 'pdf_urls' so the download
    step doesn't re-scrape the page. Non-exam sections pass through untouched
    (their PDFs are still discovered lazily at download time).
    """
    expanded: list[dict] = []
    for s in sections:
        if s["category"] != "exams":
            expanded.append(s)
            continue

        print(f"  scanning {s['name']} for exams/solutions ...")
        time.sleep(REQUEST_DELAY)
        pdf_urls = find_pdf_urls(session, s["url"])
        solutions = [u for u in pdf_urls if _is_solution_pdf(u)]
        sol_set = set(solutions)
        questions = [u for u in pdf_urls if u not in sol_set]

        if questions and solutions:
            expanded.append({**s, "category": "exam",
                             "name": f"{s['name']} — exam",
                             "pdf_urls": questions})
            expanded.append({**s, "category": "exam_solution",
                             "name": f"{s['name']} — exam_solution",
                             "pdf_urls": solutions})
        elif solutions:                       # solutions only
            expanded.append({**s, "category": "exam_solution", "pdf_urls": solutions})
        else:                                 # questions only (or empty)
            expanded.append({**s, "category": "exam", "pdf_urls": questions})
    return expanded


def choose_sections(sections: list[dict]) -> list[dict]:
    print(f"\nDownloadable sections found:\n")
    for i, s in enumerate(sections, 1):
        print(f"  {i}. {s['name']}  [{s['category']}]")
    all_opt = len(sections) + 1
    print(f"  {all_opt}. Both / All of the above")

    prompt = "\nEnter number(s) separated by commas, or press Enter for all: "
    while True:
        raw = input(prompt).strip()
        prompt = "Invalid — enter numbers from the list above, separated by commas: "
        if not raw:
            return sections
        tokens = [t.strip() for t in raw.replace(" ", ",").split(",") if t.strip()]
        selected, valid = [], True
        for t in tokens:
            if not t.isdigit():
                valid = False
                break
            n = int(t)
            if n == all_opt:
                return sections
            if 1 <= n <= len(sections):
                if sections[n - 1] not in selected:
                    selected.append(sections[n - 1])
            else:
                valid = False
                break
        if valid and selected:
            return selected


# ---------------------------------------------------------------------------
# PDF discovery within a section page
# ---------------------------------------------------------------------------

def _is_pdf_url(url: str) -> bool:
    return urlparse(url).path.lower().endswith(".pdf")


def find_pdf_urls(session: requests.Session, section_url: str) -> list[str]:
    """Find every PDF asset reachable from a section page.

    Two layouts exist on OCW:
      - "list" pages embed the asset link directly (a.resource-thumbnail /
        a.download-file) right on the section page.
      - "table" pages (e.g. pages/lecture-notes/) only link to a
        /resources/<slug>/ sub-page, which itself embeds the asset link.
    """
    soup = get_soup(session, section_url)
    if soup is None:
        return []

    pdf_urls: set[str] = set()

    direct_links = soup.select("a.resource-thumbnail[href], a.download-file[href]")
    for a in direct_links:
        url = urljoin(section_url, a["href"])
        if _is_pdf_url(url):
            pdf_urls.add(url)

    # Sub-pages we still need to visit: any /resources/ link not already
    # resolved to a PDF directly on this page.
    subpages: set[str] = set()
    for a in soup.find_all("a", href=True):
        href = urljoin(section_url, a["href"])
        if "/resources/" in urlparse(href).path:
            subpages.add(href)

    for sub_url in sorted(subpages):
        time.sleep(REQUEST_DELAY)
        sub_soup = get_soup(session, sub_url)
        if sub_soup is None:
            continue
        link = sub_soup.select_one("a.download-file[href], a.resource-thumbnail[href]")
        if link:
            url = urljoin(sub_url, link["href"])
            if _is_pdf_url(url):
                pdf_urls.add(url)

    return sorted(pdf_urls)


# ---------------------------------------------------------------------------
# Download
# ---------------------------------------------------------------------------

def download_pdf(session: requests.Session, url: str, dest_dir: Path, force: bool) -> bool:
    dest_dir.mkdir(parents=True, exist_ok=True)
    filename = Path(urlparse(url).path).name
    dest_path = dest_dir / filename

    if dest_path.exists() and not force:
        print(f"  skip {filename} (exists)")
        return False

    try:
        resp = session.get(url, headers=HEADERS, stream=True, timeout=60)
        resp.raise_for_status()
    except requests.RequestException as e:
        print(f"  ✗ {filename}: {e}")
        return False

    total = int(resp.headers.get("content-length", 0)) or None
    with open(dest_path, "wb") as f, tqdm(
        total=total, unit="B", unit_scale=True, desc=f"  {filename}", leave=False
    ) as bar:
        for chunk in resp.iter_content(chunk_size=8192):
            f.write(chunk)
            bar.update(len(chunk))

    print(f"  done {filename}")
    return True


def course_slug(course_url: str) -> str:
    return urlparse(course_url).path.strip("/").split("/")[-1]


def dest_dir_for(category: str, slug: str) -> Path:
    base = DOCS_RAW_DIR if category == "documents" else EXAMS_RAW_DIR
    return base / slug


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    ap = argparse.ArgumentParser(description="Search MIT OCW and download course PDFs.")
    ap.add_argument("--keyword", default=None, help="Search keyword (skips the prompt).")
    ap.add_argument("--force", action="store_true", help="Re-download files that already exist.")
    args = ap.parse_args()

    session = requests.Session()
    keyword = args.keyword or input(
        "Enter a keyword to search MIT OCW courses (or paste a course URL directly): "
    ).strip()
    if not keyword:
        sys.exit("No keyword given.")

    if is_ocw_course_url(keyword):
        course = course_from_url(session, keyword)
        if course is None:
            sys.exit(f"Couldn't load course page: {keyword}")
    else:
        courses = search_courses(session, keyword)
        if not courses:
            sys.exit("No courses found for that keyword. Re-run with the course's OCW URL instead.")

        course = choose_course(session, courses)
        if course is None:
            sys.exit("Cancelled.")

    print(f"\n→ Course: {course['title']}\n  {course['url']}")
    time.sleep(REQUEST_DELAY)

    sections = parse_course_sections(session, course["url"])
    if not sections:
        sys.exit("No downloadable sections (Lecture Notes / Exams / Assignments / ...) found on this course page.")

    sections = expand_exam_sections(session, sections)
    chosen = choose_sections(sections)
    slug = course_slug(course["url"])

    total_downloaded = 0
    for section in chosen:
        print(f"\n▶ {section['name']}  ({section['url']})")
        # Exam sections were already scraped (and split) in expand_exam_sections.
        pdf_urls = section.get("pdf_urls")
        if pdf_urls is None:
            time.sleep(REQUEST_DELAY)
            pdf_urls = find_pdf_urls(session, section["url"])
        if not pdf_urls:
            print("  no PDFs found in this section")
            continue

        dest_dir = dest_dir_for(section["category"], slug)
        print(f"  {len(pdf_urls)} PDF(s) -> {dest_dir.relative_to(ROOT)}/")
        for url in pdf_urls:
            if download_pdf(session, url, dest_dir, args.force):
                total_downloaded += 1
            time.sleep(REQUEST_DELAY)

    print(f"\n✅ Done. {total_downloaded} new PDF(s) downloaded.")


if __name__ == "__main__":
    main()
