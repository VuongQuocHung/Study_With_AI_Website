"""
qa_ingest.py  —  multi-source Q&A ingestion (standard library only).

Routes each markdown file to the right adapter and returns ONE common schema.
Captures illustration images into an `images` list (text fields stay clean).
Writes no JSON; `ingest_dir` / `ingest_file` return Python lists.

Adapters
  - parse_exam        Stanford-style exams: '(N points)' + 'Solution:'
  - parse_qa_headings GitHub Q&A: TOC topics + '### Qn: ... ###' + 'Answer:'
  - parse_with_llm    stub for genuinely unstructured prose (wire in your LLM)

Record schema (top-level keys, identical across sources):
  id, uid, source_origin{..., source_type}, topic, sub_label, question_format,
  points, difficulty, difficulty_confidence, difficulty_votes, question, answer,
  images[...]

Each image: {role: question|answer|context, alt, src, kind: local|url, resolved}
  - local images: resolved = local_image_base + src  (so your chatbot can serve them)
  - remote images: resolved = direct image URL (github 'blob' links -> raw)
"""

import os
import re
import hashlib
import unicodedata

# =============================================================== images ======

_IMG_MD_RE   = re.compile(r"!\[([^\]]*)\]\(([^)]+)\)")
_IMG_HTML_RE = re.compile(r"<img[^>]+src=[\"']([^\"']+)[\"']", re.IGNORECASE)

def _github_raw(url: str) -> str:
    """Turn a github 'blob' page URL into a directly-renderable raw URL."""
    m = re.match(r"https://github\.com/([^/]+)/([^/]+)/blob/(.+)", url)
    if m:
        return f"https://raw.githubusercontent.com/{m.group(1)}/{m.group(2)}/{m.group(3)}"
    return url

def _image_obj(role, alt, src, local_image_base):
    src = src.strip()
    if re.match(r"https?://", src, re.IGNORECASE):
        kind, resolved = "url", _github_raw(src)
    else:
        kind = "local"
        resolved = os.path.join(local_image_base, src) if local_image_base else src
    return {"role": role, "alt": alt.strip(), "src": src, "kind": kind, "resolved": resolved}

def extract_images(text, role, local_image_base=None):
    """Pull markdown + html images out of a block, tagged with their role."""
    out = []
    for m in _IMG_MD_RE.finditer(text):
        out.append(_image_obj(role, m.group(1), m.group(2), local_image_base))
    for m in _IMG_HTML_RE.finditer(text):
        out.append(_image_obj(role, "", m.group(1), local_image_base))
    return out

# =============================================================== shared ======

def clean(text: str) -> str:
    """Strip markdown noise (incl. image syntax) but keep LaTeX / option lists."""
    text = re.sub(r"<span[^>]*>\s*</span>", "", text)
    text = _IMG_MD_RE.sub("", text)
    text = _IMG_HTML_RE.sub("", text)
    text = text.replace("```", "")
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()

def _uid(filename, question):
    return hashlib.md5(f"{filename}:{question}".encode()).hexdigest()[:12]

_DIFFICULTIES = ("Easy", "Medium", "Hard")

def _common(record):
    record.setdefault("points", None)
    record.setdefault("difficulty", None)
    record.setdefault("context", "")
    record.setdefault("options", [])
    record.setdefault("answer_keys", [])
    record.setdefault("multi_select", False)
    record.setdefault("requires_figure", False)
    record.setdefault("images", [])
    # A source-provided (gold) difficulty is maximally confident by definition;
    # records with no difficulty yet stay null until Stage 4 classifies them.
    if record["difficulty"] in _DIFFICULTIES:
        record["difficulty_confidence"] = 1.0
        record["difficulty_votes"] = {d: (1.0 if d == record["difficulty"] else 0.0)
                                       for d in _DIFFICULTIES}
    else:
        record["difficulty_confidence"] = None
        record["difficulty_votes"] = None
    return record

def looks_mcq(question_text):
    opt = re.compile(r"^\s*[-*]?\s*\((?:[ivxl]{1,4}|[a-z])\)\s+", re.IGNORECASE)
    return sum(bool(opt.match(l)) for l in question_text.splitlines()) >= 2


# ----------------------------------------------------- mcq / figure helpers ==

_OPTION_LINE_RE = re.compile(
    r"^\s*[-*]?\s*\(([ivxl]{1,4}|[a-z])\)\s+(.*\S)\s*$", re.IGNORECASE)
_KEY_RE = re.compile(r"\(([ivxl]{1,4}|[a-z])\)", re.IGNORECASE)
_FIG_REF_RE = re.compile(
    r"\b(figure|fig\.|the following (network|pipeline|diagram|architecture|model)|"
    r"shown (above|below)|depicted|presented in figure)\b", re.IGNORECASE)

def parse_mcq_options(question_text):
    opts = []
    for ln in question_text.splitlines():
        m = _OPTION_LINE_RE.match(ln)
        if m:
            opts.append({"label": m.group(1).lower(), "text": m.group(2).strip()})
    return opts

def parse_answer_keys(answer_text):
    return [k.lower() for k in _KEY_RE.findall(answer_text or "")]

def needs_figure(question_text, images):
    if any(im["role"] in ("question", "context") for im in images):
        return True
    return bool(_FIG_REF_RE.search(question_text))

# a bare lead-in: a labelled line with NO points that introduces shared setup
# for the following subpart(s). We only look for these in the ANSWER tail, so MCQ
# option lines (which live in the question) can never be mistaken for one.
_BARE_LEADIN_RE = re.compile(
    r"^\s*(?:<span[^>]*>\s*</span>\s*)?[-*]?\s*\(([a-hj-uw-z])\)\s+\S",
    re.IGNORECASE)

def _is_roman(lbl):
    return bool(re.fullmatch(r"[ivxl]+", lbl or "", re.IGNORECASE))

def _leadin_split(a_lines):
    """Return idx of the first answer-tail line that starts a context lead-in
    for the NEXT subpart, else None. Restricted to single alpha labels (a-h,...)
    so roman option/enumeration lines and '1 -'/'2 -' lists are never matched."""
    for i, ln in enumerate(a_lines):
        if _BARE_LEADIN_RE.match(ln) and not _POINTS_RE.search(ln):
            return i
    return None

# ====================================================== Stanford exam ========

_POINTS_RE   = re.compile(r"\((\d+)\s*points?\)", re.IGNORECASE)
_LABEL_RE    = re.compile(r"\(([a-z]{1,2}|[ivxl]{1,4})\)", re.IGNORECASE)
_SUBQ_RE     = re.compile(
    r"^\s*(?:#+\s*)?(?:\*+\s*)?(?:<span[^>]*>\s*</span>\s*)?[-*]?\s*"
    r"\(([a-z]{1,2}|[ivxl]{1,4})\)\s*\(\s*\d+\s*points?\s*\)",
    re.IGNORECASE,
)
_SECTION_RE  = re.compile(r"^#+\s*Question\s+(\d+)\s*\((.+?)\)\s*$", re.IGNORECASE)
_SOLUTION_RE = re.compile(r"^\s*(?:#+\s*)?(?:\*+\s*)?(?:Solution|Answer)\s*:?\s*\**\s*", re.IGNORECASE)

# Some sources (e.g. MIT 18.06) only put points on the top-level numbered problem
# ("1. (30 points)") and leave lettered subparts bare ("(a) Find the matrix...").
# These two patterns are a fallback used only when _SUBQ_RE finds no openers at all,
# so Stanford-style parsing (points glued to the subpart label) is never affected.
_PROBLEM_PTS_RE = re.compile(r"^\s*\d+\.\s*\(\s*(\d+)\s*points?\s*\)", re.IGNORECASE)
_BARE_OPENER_RE = re.compile(r"^\s*\(([a-z]{1,2}|[ivxl]{1,4})\)\s+\S", re.IGNORECASE)

def difficulty_from_points(points):
    if points <= 1:
        return "Easy"
    if points == 2:
        return "Medium"
    return "Hard"

def _exam_header(lines):
    course = exam = term = institution = None
    for ln in lines[:20]:
        s = re.sub(r"<span[^>]*>\s*</span>", "", ln).strip()
        if not s:
            continue
        h = re.match(r"^#+\s*(.+?)\s*$", s)
        text = h.group(1).strip() if h else s
        if h and re.search(r"Examination|Final|Midterm|Quiz", text, re.IGNORECASE):
            exam = exam or text
        elif h and course is None and not re.search(r"Examination", text, re.IGNORECASE):
            course = text
        m = re.search(r"((?:Fall|Autumn|Winter|Spring|Summer)\s+(?:Quarter\s+)?\d{4})\s+(.*)",
                      text, re.IGNORECASE)
        if m:
            term = term or m.group(1).strip()
            institution = institution or m.group(2).strip()
    return course, exam, term, institution

def parse_exam(md_text, filename, local_image_base=None):
    lines = md_text.splitlines()
    course, exam, term, institution = _exam_header(lines)

    sections = []
    for i, ln in enumerate(lines):
        m = _SECTION_RE.match(ln.strip())
        if m:
            topic = re.sub(r",?\s*\d+\s*points?\s*$", "", m.group(2), flags=re.IGNORECASE).strip()
            sections.append((i, topic, f"Question {m.group(1)}: {topic}"))

    def section_for(idx):
        cur = ("General", "General")
        for s in sections:
            if s[0] <= idx:
                cur = (s[1], s[2])
            else:
                break
        return cur

    openers = [i for i, ln in enumerate(lines) if _SUBQ_RE.match(ln)]
    # Fallback for sources with no per-subpart points (e.g. MIT 18.06): treat bare
    # "(a) ..." lines as openers, and look up each one's points from the nearest
    # preceding top-level "N. (M points)" header instead of from the block itself.
    if not openers:
        openers = [i for i, ln in enumerate(lines) if _BARE_OPENER_RE.match(ln)]
    problem_pts = [(i, int(m.group(1))) for i, ln in enumerate(lines)
                   if (m := _PROBLEM_PTS_RE.match(ln))]
    def points_for_line(idx):
        pts = None
        for pi, p in problem_pts:
            if pi <= idx:
                pts = p
            else:
                break
        return pts
    opener_set = set(openers)
    section_starts = [s[0] for s in sections]
    boundaries = sorted(set(openers + section_starts + [len(lines)]))
    def next_boundary(start):
        return next(b for b in boundaries if b > start)

    # Section preamble (between a section header and its first opener) carries
    # BOTH the figures and the setup prose shared by that whole problem. Attach
    # it to the first opener of the section.  (Previously only images were kept.)
    preamble_by_opener = {}
    for si, (sline, _, _) in enumerate(sections):
        snext = sections[si + 1][0] if si + 1 < len(sections) else len(lines)
        first_op = next((o for o in openers if sline <= o < snext), None)
        if first_op is not None and first_op > sline + 1:
            span = "\n".join(lines[sline + 1:first_op])
            preamble_by_opener[first_op] = {
                "text": clean(span),
                "images": extract_images(span, "context", local_image_base),
            }

    records, counter = [], 0
    stem = os.path.splitext(os.path.basename(filename))[0]
    carry = {"text": "", "images": []}      # context carried forward from prev block

    for idx, start in enumerate(openers):
        end = next_boundary(start)
        block = "\n".join(lines[start:end])

        pm = _POINTS_RE.search(block)
        points = int(pm.group(1)) if pm else points_for_line(start)
        if points is None:
            continue
        lbl = _LABEL_RE.search(block)
        sub_label = lbl.group(1) if lbl else ""

        # Context inheritance:
        #  - clear at a new section, or when a new top-level (alpha) part begins;
        #  - keep ("sticky") for roman child subparts so siblings share the lead-in.
        crossed_section = idx > 0 and section_for(openers[idx-1])[1] != section_for(start)[1]
        if crossed_section or start in preamble_by_opener or not _is_roman(sub_label):
            carry = {"text": "", "images": []}

        q_lines, a_lines, in_answer = [], [], False
        for ln in block.splitlines():
            if not in_answer and _SOLUTION_RE.match(ln):
                in_answer = True
                tail = _SOLUTION_RE.sub("", ln).strip()
                if tail:
                    a_lines.append(tail)
                continue
            (a_lines if in_answer else q_lines).append(ln)

        # Split off any context lead-in sitting in the answer tail: it belongs to
        # the NEXT subpart(s), not this one. It becomes the sticky carry.
        carry_after = None
        cut = _leadin_split(a_lines)
        if cut is not None:
            tail_block = "\n".join(a_lines[cut:])
            a_lines = a_lines[:cut]
            carry_after = {
                "text": clean(tail_block),
                "images": extract_images(tail_block, "context", local_image_base),
            }

        q_raw, a_raw = "\n".join(q_lines), "\n".join(a_lines)

        # context for THIS record = carried-forward lead-in + section preamble
        pre = preamble_by_opener.get(start, {"text": "", "images": []})
        ctx_text  = "\n\n".join(t for t in [carry["text"], pre["text"]] if t).strip()
        ctx_text  = re.sub(r"^\s*[-*]?\s*\([a-z]{1,2}\)\s*", "", ctx_text, flags=re.IGNORECASE)
        ctx_imgs  = carry["images"] + pre["images"]

        images = (ctx_imgs
                  + extract_images(q_raw, "question", local_image_base)
                  + extract_images(a_raw, "answer", local_image_base))

        question = re.sub(
            r"^\s*(?:[-*]\s*)?\(([a-z]{1,2}|[ivxl]{1,4})\)\s*(?:\(\s*\d+\s*points?\s*\)\s*)?",
            "", clean(q_raw), flags=re.IGNORECASE).strip()
        answer = clean(a_raw)
        if not question or not answer:
            if carry_after is not None:
                carry = carry_after
            continue

        is_mcq = looks_mcq(question)
        options = parse_mcq_options(question) if is_mcq else []
        answer_keys = parse_answer_keys(answer) if is_mcq else []

        topic, section_label = section_for(start)
        counter += 1
        rec = {
            "id": f"{stem}_{counter:03d}",
            "uid": _uid(filename, question),
            "source_origin": {
                "course": course, "exam": exam, "term": term,
                "institution": institution, "section": section_label,
                "source_type": "stanford_exam",
                "display": " — ".join(p for p in [
                    course, ", ".join(x for x in [exam, term, institution] if x)] if p),
            },
            "topic": topic,
            "sub_label": sub_label,
            "question_format": "multiple_choice" if is_mcq else "short_answer",
            "points": points,
            "difficulty": difficulty_from_points(points),
            "context": ctx_text,
            "question": question,
            "options": options,
            "answer_keys": answer_keys,
            "multi_select": len(answer_keys) > 1,
            "answer": answer,
            "requires_figure": needs_figure(question + " " + ctx_text, images),
            "images": images,
        }
        records.append(_common(rec))
        if carry_after is not None:
            carry = carry_after
    return records

# ======================================================= GitHub Q&A ==========

_ANCHOR_RE   = re.compile(r"^(#{2,4})\s+Q(\d+)\s*[:.]?\s*(.*?)\s*#*\s*$", re.MULTILINE)
_QA_SPLIT_RE = re.compile(r"^#+\s*Questions?\s*&\s*Answers?\s*#*\s*$", re.MULTILINE | re.IGNORECASE)
_TOC_TOPIC_RE= re.compile(r"^##\s+(.+?)\s*#*\s*$")
_TOC_ITEM_RE = re.compile(r"^\*\s*\[Q(\d+)", re.IGNORECASE)
_ANS_PREFIX  = re.compile(r"^\s*Answer\s*:\s*", re.IGNORECASE)
_H1_LINE     = re.compile(r"^#\s+.+?\s*#*\s*$", re.MULTILINE)

def parse_qa_headings(md_text, filename, local_image_base=None):
    title = None
    m = re.search(r"^#\s+(.+?)\s*#*\s*$", md_text, re.MULTILINE)
    if m:
        title = m.group(1).strip()

    repo = url = None
    lm = re.search(r"https://github\.com/([^/]+/[^/)\s]+)", md_text)
    if lm:
        url, repo = lm.group(0), lm.group(1)

    split = _QA_SPLIT_RE.search(md_text)
    toc_part = md_text[: split.start()] if split else ""
    body     = md_text[split.end():]   if split else md_text

    topic_of, cur_topic = {}, None
    for ln in toc_part.splitlines():
        h = _TOC_TOPIC_RE.match(ln)
        if h and not re.match(r"Questions", h.group(1), re.IGNORECASE):
            cur_topic = h.group(1).strip()
            continue
        qm = _TOC_ITEM_RE.match(ln)
        if qm and cur_topic:
            topic_of[int(qm.group(1))] = cur_topic

    anchors = list(_ANCHOR_RE.finditer(body))
    records, counter = [], 0
    stem = os.path.splitext(os.path.basename(filename))[0]

    for i, a in enumerate(anchors):
        qnum  = int(a.group(2))
        qtext = unicodedata.normalize("NFKC", a.group(3).strip())
        start = a.end()
        end   = anchors[i + 1].start() if i + 1 < len(anchors) else len(body)
        raw   = _ANS_PREFIX.sub("", body[start:end])
        images = extract_images(raw, "answer", local_image_base)   # github -> url, raw-normalized
        ans   = clean(unicodedata.normalize("NFKC", _H1_LINE.sub("", raw)))
        if not qtext:
            continue
        counter += 1
        topic = topic_of.get(qnum)
        rec = {
            "id": f"{stem}_{counter:03d}",
            "uid": _uid(filename, qtext),
            "source_origin": {
                "title": title, "source_type": "github", "repo": repo, "url": url,
                "section": topic, "display": f"{title} (GitHub: {repo})" if repo else title,
            },
            "topic": topic,
            "sub_label": f"Q{qnum}",
            "question_format": "short_answer",
            "question": qtext,
            "answer": ans,
            "images": images,
        }
        records.append(_common(rec))
    return records

# ======================================================= LLM fallback ========

def parse_with_llm(md_text, filename, local_image_base=None):
    """
    Stub for sources with no reliable structure. When you wire in your LLM:
      - chunk the WHOLE document (sliding window + overlap), never md_text[:4000]
      - force this schema, json.loads + validate each record, retry on bad JSON
      - capture images with extract_images() the same way the adapters do
    """
    raise NotImplementedError(
        f"No deterministic adapter matched {os.path.basename(filename)}; "
        "route this file to the chunked-LLM extractor."
    )

# ============================================================== router ========

def detect_format(md_text):
    if re.search(r"\(\d+\s*points?\)", md_text, re.IGNORECASE) and \
            ("Solution" in md_text or "Answer" in md_text):
        return "exam"
    if _ANCHOR_RE.search(md_text) or _QA_SPLIT_RE.search(md_text):
        return "qa_headings"
    return "llm"

_ADAPTERS = {
    "exam": parse_exam,
    "qa_headings": parse_qa_headings,
    "llm": parse_with_llm,
}

def ingest_file(path, local_image_base=None):
    """Return (detected_format, [records]) for one markdown file."""
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    fmt = detect_format(text)
    return fmt, _ADAPTERS[fmt](text, path, local_image_base)

def ingest_dir(root_dir, local_image_base=None, verbose=True):
    """
    Walk a folder, route every .md file, return a flat list of records.
    local_image_base: prefix prepended to relative (local) image paths, e.g.
                      'data/processed' so resolved points to where you stored them.
    """
    all_pairs = []
    for root, _, files in os.walk(root_dir):
        for f in sorted(files):
            if not f.endswith(".md"):
                continue
            path = os.path.join(root, f)
            try:
                fmt, pairs = ingest_file(path, local_image_base)
                all_pairs.extend(pairs)
                if verbose:
                    n_img = sum(len(r["images"]) for r in pairs)
                    print(f"{f[:44]:44s} [{fmt:11s}] -> {len(pairs):3d} pairs, {n_img:2d} images")
            except NotImplementedError as e:
                if verbose:
                    print(f"{f[:44]:44s} [SKIPPED]    {e}")
    if verbose:
        answered = sum(bool(r.get("answer")) for r in all_pairs)
        with_img = sum(bool(r["images"]) for r in all_pairs)
        print(f"\nTotal: {len(all_pairs)} pairs "
              f"({answered} with answers, {len(all_pairs)-answered} empty, {with_img} with images)")
    return all_pairs


if __name__ == "__main__":
    import sys
    base = sys.argv[2] if len(sys.argv) > 2 else None
    records = ingest_dir(sys.argv[1] if len(sys.argv) > 1 else ".", local_image_base=base)
    # no JSON written; `records` is the in-memory result
