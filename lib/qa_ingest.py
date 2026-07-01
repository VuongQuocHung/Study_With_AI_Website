"""
qa_ingest.py  —  multi-source Q&A ingestion (standard library only).

Routes each markdown file to the right adapter and returns ONE common schema.
Captures illustration images into an `images` list (text fields stay clean).
Writes no JSON; `ingest_dir` / `ingest_file` return Python lists.

Adapters
  - parse_exam        Stanford-style exams: '(N points)' + 'Solution:'
  - parse_qa_headings GitHub Q&A: TOC topics + '### Qn: ... ###' + 'Answer:'
  - parse_with_llm    stub for genuinely unstructured prose (wire in your LLM)

Record schema (top-level keys, identical across sources). Stage 2 is strictly Q&A
extraction — difficulty/options/answer_keys/multi_select are NOT produced here
(difficulty + its confidence/votes are stamped later by Stage 4). The OUTPUT
records (normalised by `to_output_record` on the way out) match the curated
target format:
  id (int), uid, source_origin{institution, course, exam}, topic, sub_topic,
  question_format, question_format_confidence, question_format_probs,
  points, question, answer, images[...]
`question_format` is chosen from a FIXED list (QUESTION_FORMATS); the model returns
a probability per format, from which we record the argmax (question_format), its
probability (question_format_confidence), and the full per-format map
(question_format_probs).
Adapters may carry extra internal fields (context, sub_label, term, ...) but
those are dropped by `to_output_record` before the records leave ingest_dir.

Each image: {role: question|answer|context, alt, src, kind: local|url, resolved}
  - local images: resolved = local_image_base + src  (so your chatbot can serve them)
  - remote images: resolved = direct image URL (github 'blob' links -> raw)
"""

import os
import re
import json
import hashlib
import unicodedata

import checkpoint  # sibling lib module — shared resume/checkpoint helper

# ========================================================= question format ====
#
# A FIXED, closed vocabulary of question formats. The LLM (and the deterministic
# adapters) may only choose from this list — no free-form labels — so the field is
# always one of a known set. The model returns a probability for each plausible
# format; we project that onto this list, pick the argmax as `question_format`,
# expose the top probability as `question_format_confidence`, and the full
# per-format map as `question_format_probs`.
QUESTION_FORMATS = [
    "short_answer",            # a brief written answer / definition
    "multiple_choice",         # pick from enumerated options
    "true_false",              # boolean judgement
    "fill_in_blank",           # complete a missing term/value
    "calculation",             # compute a numeric/symbolic result
    "calculation_justification",  # compute AND explain the working
    "proof",                   # prove/derive a statement formally
    "pseudocode",              # write an algorithm / code
    "schema_design",           # design a schema / data model
    "diagram_analysis",        # read/analyse a figure, schedule, or log
    "design_proposal",         # propose & justify a design/approach
    "concept_explanation",     # explain a concept, optionally with an example
    "other",                   # catch-all: fits none of the named formats above
]
_QF_SET = set(QUESTION_FORMATS)
DEFAULT_QUESTION_FORMAT = "short_answer"


def _normalize_format_probs(raw):
    """Coerce a model-returned {format: weight} mapping into a clean distribution
    over QUESTION_FORMATS: drop labels outside the fixed list, ignore non-positive
    weights, then renormalise so the kept weights sum to 1. Returns {} when nothing
    usable is left (caller falls back to the default format)."""
    probs = {}
    if isinstance(raw, dict):
        for k, v in raw.items():
            if k in _QF_SET and isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0:
                probs[k] = probs.get(k, 0.0) + float(v)
    total = sum(probs.values())
    if total <= 0:
        return {}
    return {k: v / total for k, v in probs.items()}


def question_format_fields(raw_probs):
    """Project a raw {label: weight} mapping onto the fixed format list.

    `raw_probs` may be partial model output or a deterministic {label: 1.0}. Returns
    (question_format, question_format_confidence, question_format_probs):
      - question_format            argmax label (always in QUESTION_FORMATS)
      - question_format_confidence  its probability (the highest), in [0, 1]
      - question_format_probs       full {fmt: prob} map over every QUESTION_FORMATS
                                    entry (0.0 where the model gave no mass), rounded.
    """
    probs = _normalize_format_probs(raw_probs)
    if not probs:
        probs = {DEFAULT_QUESTION_FORMAT: 1.0}
    full = {fmt: round(probs.get(fmt, 0.0), 4) for fmt in QUESTION_FORMATS}
    best = max(QUESTION_FORMATS, key=lambda f: full[f])
    return best, full[best], full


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

# =========================================================== institution =====

# Known facility / institution names. The exams come from MIT OCW, but the
# detector also recognises the other schools whose problem sets fall through to
# the LLM adapter, so source_origin.institution is filled for them too. Each
# pattern is tried in order; the first hit wins. The MIT pattern uses
# letter-boundaries (not \b) so it matches both the prose "MIT" and the
# course-token form "..._MIT6_006S20" — where "_" is a word char, so \b never
# fires — while still rejecting words like "mitigation"/"submit".
_INSTITUTIONS = [
    ("MIT",       r"(?<![a-z])MIT(?![a-z])|Massachusetts\s+Institute\s+of\s+Technology"),
    ("Stanford",  r"\bStanford\b"),
    ("Berkeley",  r"\b(?:UC\s*)?Berkeley\b"),
    ("CMU",       r"\bCarnegie\s+Mellon\b|\bCMU\b"),
    ("Harvard",   r"\bHarvard\b"),
    ("Princeton", r"\bPrinceton\b"),
]

def _detect_institution(*texts):
    """Best-effort facility name (MIT, Stanford, ...) from any of the given
    strings — typically the document text and/or the file-stem provenance token
    (e.g. "MIT6_006S20"). Returns None when no known institution is recognised."""
    blob = " ".join(t for t in texts if t)
    for name, pat in _INSTITUTIONS:
        if re.search(pat, blob, re.IGNORECASE):
            return name
    return None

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

def _common(record):
    # Stage 2 is strictly Q&A extraction — no difficulty/MCQ classification. The
    # difficulty label and its confidence/votes are added later by Stage 4, and the
    # MCQ fields (options/answer_keys/multi_select) were dropped from the schema.
    record.setdefault("points", None)
    record.setdefault("context", "")
    record.setdefault("images", [])
    return record

# `looks_mcq` is kept only to set question_format ("multiple_choice"/"short_answer");
# the MCQ option/answer-key parsing was removed with those schema fields.
def looks_mcq(question_text):
    opt = re.compile(r"^\s*[-*]?\s*\((?:[ivxl]{1,4}|[a-z])\)\s+", re.IGNORECASE)
    return sum(bool(opt.match(l)) for l in question_text.splitlines()) >= 2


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

def parse_exam(md_text, filename, local_image_base=None, **_):
    lines = md_text.splitlines()
    course, exam, term, institution = _exam_header(lines)
    # The header heuristic only finds an institution when one trails the term line;
    # fall back to a name-scan over the whole document so the facility is still set.
    institution = institution or _detect_institution(md_text)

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
        # Deterministic detection → a certain (prob 1.0) assignment onto the fixed list.
        qf, qf_conf, qf_probs = question_format_fields(
            {"multiple_choice" if is_mcq else "short_answer": 1.0})

        topic, section_label = section_for(start)
        counter += 1
        rec = {
            "id": f"{stem}_{counter:03d}",
            "uid": _uid(filename, question),
            "source_origin": {
                "course": course, "exam": exam, "term": term,
                "institution": institution, "section": section_label,
            },
            "topic": topic,
            "sub_label": sub_label,
            "question_format": qf,
            "question_format_confidence": qf_conf,
            "question_format_probs": qf_probs,
            "points": points,
            "context": ctx_text,
            "question": question,
            "answer": answer,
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

def parse_qa_headings(md_text, filename, local_image_base=None, **_):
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
        qf, qf_conf, qf_probs = question_format_fields({"short_answer": 1.0})
        rec = {
            "id": f"{stem}_{counter:03d}",
            "uid": _uid(filename, qtext),
            "source_origin": {
                "title": title, "repo": repo, "url": url,
                "section": topic,
            },
            "topic": topic,
            "sub_label": f"Q{qnum}",
            "question_format": qf,
            "question_format_confidence": qf_conf,
            "question_format_probs": qf_probs,
            "question": qtext,
            "answer": ans,
            "images": images,
        }
        records.append(_common(rec))
    return records

# ======================================================= LLM fallback ========
#
# Deterministic adapters only fire when a source's structure is recognised
# (parenthesised points + "Solution:", or GitHub Q&A headings). Everything else
# — varied/unknown layouts, messy OCR Markdown, future Stanford/Berkeley/uploads
# — lands here and is extracted by an instruct model (default: a cheap OpenAI model,
# no GPU; 'ollama' for a local DeepSeek-style model). No GPU is needed to import this
# module: `requests` is imported lazily and a GPU-free 'mock' backend exists for
# local testing.

_LLM_SYS = (
    "You extract question-answer pairs from one chunk of an exam or problem set. "
    "The text may be messy OCR/Markdown with LaTeX. Respond with ONLY a JSON object: "
    '{"qa_pairs": [{"question": str, "answer": str, "context": str, '
    '"topic": str|null, "sub_topic": str|null, '
    '"question_format_probs": {<format>: float}, '
    '"points": int|null}]}.\n'
    "Rules:\n"
    "- 'question': ONLY the specific thing being asked, kept concise. Do NOT copy "
    "the problem setup, scenario, tables, or preamble into it.\n"
    "- 'context': the shared setup needed to understand the question (the scenario, "
    "definitions, a referenced table/figure). For the sub-questions of one problem, "
    "put the SAME setup string in each one's context. Use \"\" if there is none. "
    "(This is used only to help you split question from setup; it is not stored.)\n"
    "- 'answer': the full worked solution/answer as written — never the problem "
    "statement.\n"
    "- Emit one pair per sub-question ((a),(b),(i),...); do not merge sub-questions.\n"
    "- SKIP administrative or non-content items: cover-page instructions ('write "
    "your name'), trivial 'OK!' answers, point/score tables, and bare headings.\n"
    "- Preserve LaTeX and any Markdown image syntax ![alt](src) verbatim inside the "
    "question/answer/context strings — do not drop or rewrite them.\n"
    "- 'topic': a short subject label (a few words, no numbering) for the broad area "
    "the question tests — take it from the nearest section heading (e.g. a section "
    "\"II Optimistic Concurrency Control\" -> \"Optimistic Concurrency Control\") or, "
    "if there is none, infer it from the content (e.g. \"Query Optimization\", "
    "\"Recovery / ARIES\"). Use null only if genuinely unclear.\n"
    "- 'sub_topic': a short, specific descriptive phrase (a few words) naming the "
    "particular concept this question is about — MORE specific than 'topic' and NOT "
    "the printed question number/letter (e.g. \"Selinger Optimizer Heuristics\", "
    "\"Physical vs Logical Logging\", \"Steal/No-Force Buffer Policy\"). Use null if "
    "genuinely unclear.\n"
    "- 'question_format_probs': scores HOW the question is answered. Keys MUST come "
    "ONLY from this fixed list (never invent a label outside it):\n"
    "    " + ", ".join(QUESTION_FORMATS) + ".\n"
    "  Use 'other' only as a last resort, when the question genuinely fits none of "
    "the named formats — prefer a specific format whenever one applies.\n"
    "  Assign a probability in [0,1] to each format you find plausible (you may omit "
    "clearly-irrelevant ones); the values express your confidence and should sum to "
    "about 1, with most of the mass on the single best fit. "
    'Example: {"calculation_justification": 0.7, "calculation": 0.2, "short_answer": 0.1}. '
    'If unsure, return {"short_answer": 1.0}.\n'
    "- 'points': copy the exact integer from an explicit \"N point(s)\" marker shown "
    "for THIS question (e.g. \"[2 points]\" -> 2, \"(5 points)\" -> 5). If the question "
    "has no such marker, use null. NEVER guess, infer from difficulty/length, sum "
    "across sub-parts, or use a problem/section/question number as the points.\n"
    "- Do NOT invent content. If the chunk has no real question+answer, return "
    '{"qa_pairs": []}.\n'
    "The LAST thing in your response must be the JSON object and nothing else."
)


def _llm_complete(messages, backend="ollama", model="deepseek-r1:8b",
                  host="http://localhost:11434", temperature=0.2, timeout=180,
                  think=True, num_ctx=16384, num_predict=8192,
                  api_key=None, base_url=None):
    """Return raw model text for one completion.

    backend='ollama' (default): HTTP call to a local `ollama serve` (same contract
    as classify_difficulty.llm_complete). backend='openai': OpenAI-compatible
    /chat/completions endpoint (key/base from env). backend='mock': deterministic
    stand-in that needs no GPU/server — used by the test suite and local dry-runs.

    think controls DeepSeek-R1's reasoning. think=True (default) lets the model
    reason before answering — slower (1-3 min/chunk) but higher-quality extraction;
    num_predict must stay generous or the reasoning pass can exhaust the budget and
    leave `content` empty. think=False prefills an EMPTY <think></think> assistant
    turn so the distill skips reasoning and emits JSON directly (fast bulk mode).
    Reasoning is the slow part locally — backend='openai' with a cheap reasoning
    model is the faster way to keep reasoning on. num_ctx sizes the window for
    chunk + prompt + JSON. For backend='openai', think is ignored (those models
    reason internally) and num_ctx/host are unused.
    """
    if backend == "ollama":
        import requests
        if not think:
            messages = messages + [{"role": "assistant",
                                    "content": "<think>\n\n</think>\n\n"}]
        resp = requests.post(
            f"{host}/api/chat",
            json={"model": model, "messages": messages, "stream": False,
                  "think": think,
                  "options": {"temperature": temperature,
                              "num_ctx": num_ctx, "num_predict": num_predict}},
            timeout=timeout,
        )
        resp.raise_for_status()
        return resp.json()["message"]["content"]
    if backend == "openai":
        return _openai_chat(messages, model=model, temperature=temperature,
                            max_tokens=num_predict, timeout=timeout,
                            api_key=api_key, base_url=base_url)
    if backend == "mock":
        return _mock_llm_complete(messages)
    raise NotImplementedError(f"backend={backend!r} not wired")


# Per-model param quirks learned at runtime so we pay the probe-and-retry cost once
# (not on every one of the hundreds of chunks in a run): "drop_temp" if the model
# rejects temperature!=1, "rename_max" if it wants max_completion_tokens.
_OPENAI_PARAM_FIXES = {}

# Running token tally for the most recent OpenAI extraction. _openai_chat adds each
# call's usage here so callers (e.g. the model-eval harness) can price a run without
# re-counting tokens. reset_usage() zeroes it before a fresh measurement.
USAGE = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0, "calls": 0}


def reset_usage():
    """Zero the cumulative OpenAI token tally (call before a measured run)."""
    USAGE.update(prompt_tokens=0, completion_tokens=0, total_tokens=0, calls=0)


def _openai_chat(messages, model, temperature, max_tokens, timeout,
                 api_key=None, base_url=None):
    """One completion from an OpenAI-compatible /chat/completions endpoint.

    Key/base default to OPENAI_API_KEY / OPENAI_BASE_URL in the environment so the
    secret never has to live in code. Reasoning models (o-series / gpt-5) reject
    temperature!=1 and rename max_tokens -> max_completion_tokens, while classic chat
    models want the originals; rather than hard-code which family `model` is, we send
    the broad set and drop/translate whichever param the API 400s on. The fix is
    cached per model in _OPENAI_PARAM_FIXES so only the first call probes.

    Note: reasoning models spend max_completion_tokens on hidden reasoning first, so
    keep max_tokens generous (callers pass num_predict) or `content` comes back empty.
    """
    import os
    import requests
    key = api_key or os.environ.get("OPENAI_API_KEY")
    if not key:
        raise RuntimeError("backend='openai' needs OPENAI_API_KEY (env or api_key=)")
    url = (base_url or os.environ.get("OPENAI_BASE_URL")
           or "https://api.openai.com/v1").rstrip("/")
    headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}

    fixes = _OPENAI_PARAM_FIXES.setdefault(model, {"drop_temp": False, "rename_max": False})
    for _ in range(4):
        body = {"model": model, "messages": messages}
        if not fixes["drop_temp"]:
            body["temperature"] = temperature
        body["max_completion_tokens" if fixes["rename_max"] else "max_tokens"] = max_tokens
        r = requests.post(f"{url}/chat/completions", json=body,
                          headers=headers, timeout=timeout)
        if r.status_code == 400:
            err = (r.json().get("error") or {}) if r.content else {}
            msg, param = err.get("message", ""), err.get("param")
            if not fixes["rename_max"] and ("max_tokens" in (param or "") or "max_tokens" in msg):
                fixes["rename_max"] = True
                continue
            if not fixes["drop_temp"] and ("temperature" in (param or "") or "temperature" in msg):
                fixes["drop_temp"] = True
                continue
        r.raise_for_status()
        j = r.json()
        u = j.get("usage") or {}
        USAGE["prompt_tokens"] += u.get("prompt_tokens", 0)
        USAGE["completion_tokens"] += u.get("completion_tokens", 0)
        USAGE["total_tokens"] += u.get("total_tokens", 0)
        USAGE["calls"] += 1
        return j["choices"][0]["message"]["content"]
    r.raise_for_status()  # exhausted retries — surface the last 400


def _mock_llm_complete(messages):
    """Tiny deterministic extractor for tests: pull '# Problem/Question ...' style
    headings and the prose after them into one pair each. Not accurate — just
    enough to exercise the chunk/dedupe/record-building path without a model."""
    chunk = messages[-1]["content"]
    pairs = []
    blocks = re.split(r"(?m)^#+\s+(?:Problem|Question)\b.*$", chunk)
    heads = re.findall(r"(?m)^#+\s+((?:Problem|Question)\b.*)$", chunk)
    for head, body in zip(heads, blocks[1:]):
        body = body.strip()
        if body:
            pairs.append({"question": head.strip(), "answer": body[:200],
                          "context": "", "points": None,
                          "question_format_probs": {"short_answer": 0.9,
                                                    "calculation": 0.1}})
    return "<think>mock</think>\n" + json.dumps({"qa_pairs": pairs})


def _extract_trailing_json(text):
    """Pull the last top-level JSON object/array out of a completion.

    Strips DeepSeek-R1 <think>...</think> blocks and ``` fences first (same
    rationale as classify_difficulty.extract_json), then brace/bracket-matches
    the trailing value so trailing prose after the JSON is tolerated.
    """
    if not text:
        raise ValueError("empty completion")
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S)
    text = re.sub(r"```(?:json)?", "", text).strip()
    opens = {"{": "}", "[": "]"}
    # Match from the first top-level opener so any trailing prose after the JSON
    # is tolerated; brace/bracket-depth tracking handles nesting.
    first = min([i for i in (text.find("{"), text.find("[")) if i != -1], default=-1)
    if first == -1:
        raise ValueError("no JSON value in completion")
    open_ch = text[first]
    close_ch = opens[open_ch]
    depth = 0
    for i in range(first, len(text)):
        if text[i] == open_ch:
            depth += 1
        elif text[i] == close_ch:
            depth -= 1
            if depth == 0:
                blob = text[first:i + 1]
                try:
                    return json.loads(blob)
                except json.JSONDecodeError:
                    # Models emit LaTeX (\frac, \beta, \mathbf, ...) as bare
                    # backslashes, which are invalid JSON. Only reached after strict
                    # parsing already failed, so we bias toward LaTeX: escape every
                    # backslash except the structural JSON escapes (\\ \" \/ \uXXXX),
                    # which also rescues \f/\b/\n/\r/\t-initial commands (\frac,
                    # \beta, ...) that strict JSON would silently turn into control
                    # chars. The \\ branch keeps already-escaped backslashes intact.
                    repaired = re.sub(
                        r'\\\\|\\(?![\\"/]|u[0-9a-fA-F]{4})',
                        lambda m: m.group(0) if m.group(0) == "\\\\" else "\\\\",
                        blob)
                    return json.loads(repaired)
    raise ValueError("unterminated JSON value")


def _chunk_markdown(text, chunk_chars=6000, overlap_chars=800):
    """Split a document into overlapping line-aligned windows.

    Whole-document extraction (not text[:N]) so nothing past the first page is
    lost; the overlap keeps a question whose answer spills across a boundary
    intact in at least one chunk, and dedupe drops the resulting repeats.
    """
    if len(text) <= chunk_chars:
        return [text]
    lines = text.splitlines(keepends=True)
    chunks, cur, cur_len = [], [], 0
    for ln in lines:
        cur.append(ln)
        cur_len += len(ln)
        if cur_len >= chunk_chars:
            chunks.append("".join(cur))
            tail, t = [], 0
            for prev in reversed(cur):
                tail.insert(0, prev)
                t += len(prev)
                if t >= overlap_chars:
                    break
            cur, cur_len = tail, t
    rest = "".join(cur).strip()
    # Don't append a final window that's only the carried-over overlap tail.
    if rest and (not chunks or rest not in chunks[-1]):
        chunks.append("".join(cur))
    return chunks


def _norm_q(q):
    return re.sub(r"\s+", " ", (q or "")).strip().lower()


# The model never sees the filename, so it can't fill source_origin by reasoning —
# the id is built in code from the file stem. Files routed here are hash-prefixed
# standardized exports whose stem encodes the provenance, e.g.
# "1564725a…e2804e2_MIT6_006S20_review3_sol". Recover what the id deterministically
# encodes: drop the leading content-hash, read the MIT course token ("MIT6_006S20")
# as the course and the remainder ("review3_sol") as the exam. term/institution/
# section aren't encoded in the id -> left null rather than guessed.
_ID_HASH_RE   = re.compile(r"^[0-9a-f]{16,}_", re.IGNORECASE)
_ID_COURSE_RE = re.compile(r"^(MIT[^_]+_[^_]+)_(.+)$", re.IGNORECASE)

def _origin_from_id(stem):
    s = _ID_HASH_RE.sub("", stem)
    m = _ID_COURSE_RE.match(s)
    course, exam = (m.group(1), m.group(2)) if m else (None, s or None)
    # The facility (e.g. "MIT") is encoded in the stem's course token — recover it
    # rather than leaving institution null.
    return {"course": course, "exam": exam, "term": None,
            "institution": _detect_institution(stem), "section": None}


# An MIT-OCW-style title line carries cleaner provenance than the hashed filename,
# e.g. "# 6.830 Database Systems: Fall 2008 Quiz I Solutions" -> course/exam split
# on the colon. We read it once from the whole document and stamp every record, so
# the source_origin matches the curated format ("6.830 Database Systems" /
# "Fall 2008 Quiz I (Solutions)") instead of the filename tokens. Falls back to
# _origin_from_id when no such heading exists.
_DOC_TITLE_RE = re.compile(
    r"^#\s+(.+?:\s*.*\b(?:quiz|exam|final|midterm|test|problem set)\b.*?)\s*$",
    re.IGNORECASE | re.MULTILINE)

def _origin_from_doc(md_text, stem):
    course = exam = None
    m = _DOC_TITLE_RE.search(md_text)
    if m and ":" in m.group(1):
        course, exam = (s.strip() for s in m.group(1).split(":", 1))
    fallback = _origin_from_id(stem)
    # institution: prefer a name found in the document, falling back to whatever the
    # stem's course token encodes (_origin_from_id).
    return {"course": course or fallback["course"],
            "exam": exam or fallback["exam"],
            "institution": _detect_institution(md_text) or fallback["institution"]}


# Leading exam cruft the model tends to copy verbatim into the question text: an
# optional "Problem 2:" / "Question 3." label and/or enumerator ("1." / "(a)"),
# optionally followed by a points marker in round or square brackets ("[6 points]:"
# / "(4 points)"). parse_exam strips this from its questions; do the same here.
_LLM_Q_PREFIX_RE = re.compile(
    r"^\s*(?:(?:problem|question)\s+\d+\s*[:.]?\s*)?"
    r"(?:\d+\.\s*)?(?:\([a-z]{1,2}\)\s*)?"
    r"(?:[\[(]\s*\d+\s*points?\s*[\])]\s*:?\s*)?",
    re.IGNORECASE)


def parse_with_llm(md_text, filename, local_image_base=None, *,
                   backend="ollama", model="deepseek-r1:8b",
                   host="http://localhost:11434", temperature=0.2, timeout=600,
                   chunk_chars=4000, overlap_chars=600, max_retries=2,
                   think=True, num_ctx=32768, num_predict=16384,
                   verbose=False, **_):
    """Extract Q&A pairs from an unstructured document with a local instruct model.

    Chunks the whole document, asks the model for {"qa_pairs": [...]} per chunk,
    validates each pair, dedupes across overlapping chunks by normalised question,
    and emits the same common schema as the deterministic adapters, with
    source_origin recovered from the id/stem (_origin_from_id). Images are recovered
    with extract_images() from whatever Markdown image syntax the model preserved in
    the question/answer text.

    think=True (default) runs DeepSeek-R1 in reasoning mode so it can fill topic /
    sub_label / points; reasoning is verbose, so num_predict is large (16384) — at the
    old 8192 the reasoning pass exhausts the budget and `content` comes back empty.
    These defaults (num_ctx=32768, num_predict=16384, timeout=600) suit a local
    Ollama model; on a small/CPU-bound machine the KV cache spills and a single
    chunk can take >10 min, so prefer the OpenAI backend unless you have the GPU.
    """
    stem = os.path.splitext(os.path.basename(filename))[0]
    chunks = _chunk_markdown(md_text, chunk_chars, overlap_chars)
    origin = _origin_from_doc(md_text, stem)

    records, seen, counter = [], set(), 0
    for ci, chunk in enumerate(chunks):
        messages = [{"role": "system", "content": _LLM_SYS},
                    {"role": "user",
                     "content": f"DOCUMENT CHUNK:\n{chunk}\n\nReturn the JSON now."}]
        pairs, last_err = None, None
        for _attempt in range(max(max_retries, 1)):
            try:
                raw = _llm_complete(messages, backend=backend, model=model,
                                    host=host, temperature=temperature, timeout=timeout,
                                    think=think, num_ctx=num_ctx, num_predict=num_predict)
                data = _extract_trailing_json(raw)
                pairs = data.get("qa_pairs", []) if isinstance(data, dict) else data
                break
            except Exception as e:                       # noqa: BLE001
                last_err = e
        if pairs is None:
            if verbose:
                print(f"  chunk {ci + 1}/{len(chunks)}: no parseable JSON ({last_err})")
            continue

        added = skipped_empty = skipped_dup = 0
        for p in pairs:
            if not isinstance(p, dict):
                continue
            question = _LLM_Q_PREFIX_RE.sub("", clean(str(p.get("question", ""))))
            answer = clean(str(p.get("answer", "")))
            ctx_text = clean(str(p.get("context", "")))
            if not question or not answer:
                skipped_empty += 1
                continue
            key = _norm_q(question)
            if key in seen:
                skipped_dup += 1
                continue
            seen.add(key)

            q_raw, a_raw = str(p.get("question", "")), str(p.get("answer", ""))
            c_raw = str(p.get("context", ""))
            images = (extract_images(c_raw, "context", local_image_base)
                      + extract_images(q_raw, "question", local_image_base)
                      + extract_images(a_raw, "answer", local_image_base))

            # Points are kept (Stage 4 classification uses them) but the model has
            # been seen to invent them — e.g. emitting 18 for a "[2 points]" problem,
            # or copying a problem number. Ground the value in the source: only trust
            # it if that exact "N point(s)" marker literally appears in this chunk;
            # otherwise drop to null rather than feed the classifier a wrong number.
            pts = p.get("points")
            pts = int(pts) if isinstance(pts, (int, float)) else None
            if pts is not None and not re.search(rf"\b{pts}\s*points?\b", chunk, re.IGNORECASE):
                pts = None

            # topic / sub_topic are extracted by the model: topic = broad area,
            # sub_topic = the specific concept. Empty/"null" values fall back to None.
            topic = clean(str(p.get("topic") or "")) or None
            sub_topic = clean(str(p.get("sub_topic") or "")) or None

            # question_format is constrained to the fixed QUESTION_FORMATS list: take
            # the model's per-format probabilities and project them on. Tolerate a
            # legacy single-label `question_format` string too.
            raw_probs = p.get("question_format_probs")
            if not isinstance(raw_probs, dict):
                legacy = p.get("question_format")
                raw_probs = {legacy: 1.0} if isinstance(legacy, str) else {}
            qf, qf_conf, qf_probs = question_format_fields(raw_probs)

            counter += 1
            rec = {
                "id": f"{stem}_{counter:03d}",
                "uid": _uid(filename, question),
                # source_origin comes from the document title (cleaner than the hashed
                # filename) with _origin_from_id as a fallback. topic / sub_topic /
                # question_format come from the model; points is grounded vs the chunk.
                "source_origin": origin,
                "topic": topic,
                "sub_topic": sub_topic,
                "question_format": qf,
                "question_format_confidence": qf_conf,
                "question_format_probs": qf_probs,
                "points": pts,
                "context": ctx_text,
                "question": question,
                "answer": answer,
                "images": images,
            }
            records.append(_common(rec))
            added += 1

        if verbose:
            print(f"  chunk {ci + 1}/{len(chunks)}: raw={len(raw)}c, "
                  f"pairs={len(pairs)}, added={added}, "
                  f"skipped_empty={skipped_empty}, dup={skipped_dup}")
    return records

# ========================================================== output schema =====

def to_output_record(rec, idx):
    """Project an internal adapter record onto the curated OUTPUT schema.

    Keeps only the curated keys in a fixed order and drops internal helpers
    (context, term/section, sub_label); source_origin keeps institution/course/
    exam. `idx` is the 1-based running
    position, written as the integer `id` so the dataset is numbered 1..N like the
    golden set. sub_topic prefers the model's descriptive value, falling back to a
    deterministic adapter's printed sub_label when that's all there is.
    """
    so = rec.get("source_origin") or {}
    # question_format trio: prefer what the adapter computed; if an older record only
    # carries a bare `question_format` string, re-derive the confidence/probs from it
    # so every output record has the full, fixed-list-projected set of fields.
    qf = rec.get("question_format")
    qf_conf = rec.get("question_format_confidence")
    qf_probs = rec.get("question_format_probs")
    if qf_probs is None:
        qf, qf_conf, qf_probs = question_format_fields({qf: 1.0} if qf else {})
    return {
        "id": idx,
        "uid": rec.get("uid"),
        "source_origin": {
            "institution": so.get("institution"),
            "course": so.get("course"),
            "exam": so.get("exam"),
        },
        "topic": rec.get("topic"),
        "sub_topic": rec.get("sub_topic") if rec.get("sub_topic") is not None
                     else (rec.get("sub_label") or None),
        "question_format": qf,
        "question_format_confidence": qf_conf,
        "question_format_probs": qf_probs,
        "points": rec.get("points"),
        "question": rec.get("question"),
        "answer": rec.get("answer"),
        "images": rec.get("images", []),
    }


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

def ingest_file(path, local_image_base=None, **llm_kw):
    """Return (detected_format, [records]) for one markdown file.

    Extra keyword args (backend, model, host, chunk_chars, ...) are forwarded to
    the adapters; only parse_with_llm consumes them, the deterministic adapters
    ignore them via **_.
    """
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    fmt = detect_format(text)
    return fmt, _ADAPTERS[fmt](text, path, local_image_base, **llm_kw)

def ingest_dir(root_dir, local_image_base=None, verbose=True,
               checkpoint_path=None, resume=False, **llm_kw):
    """
    Walk a folder, route every .md file, return a flat list of records.
    local_image_base: prefix prepended to relative (local) image paths, e.g.
                      'data/processed' so resolved points to where you stored them.
    llm_kw: forwarded to parse_with_llm for files that fall through to it
            (backend, model, host, temperature, chunk_chars, overlap_chars, ...).

    checkpoint_path: if given, the (raw, pre-`to_output_record`) pairs and the set of
                     already-processed files are saved here after EVERY file, so a run
                     killed mid-folder (lost connection / token exhaustion) can resume.
    resume: when True and a checkpoint exists, reload its pairs and SKIP files already
            recorded as processed. The caller decides resume vs. start-over (see
            lib/checkpoint.resume_decision) and clears the checkpoint when done.
    """
    state = checkpoint.load(checkpoint_path) if (checkpoint_path and resume) else None
    processed = set(state.get("processed", [])) if state else set()
    all_pairs = list(state.get("pairs", [])) if state else []
    if state and verbose:
        print(f"  ⏯ Stage 2: resuming — {len(processed)} file(s) already ingested, "
              f"{len(all_pairs)} pair(s) carried over")

    def _save_checkpoint():
        if checkpoint_path:
            checkpoint.save(checkpoint_path,
                            {"processed": sorted(processed), "pairs": all_pairs})

    for root, _, files in os.walk(root_dir):
        for f in sorted(files):
            if not f.endswith(".md"):
                continue
            path = os.path.join(root, f)
            rel = os.path.relpath(path, root_dir)
            if rel in processed:
                if verbose:
                    print(f"{f[:44]:44s} [DONE]       (checkpoint — skipped)")
                continue
            try:
                # Forward verbose to the adapters too, so the LLM extractor logs its
                # per-chunk failures (timeouts / unparseable JSON) instead of a file
                # silently summarising as "0 pairs" with no reason.
                fmt, pairs = ingest_file(path, local_image_base, verbose=verbose, **llm_kw)
                all_pairs.extend(pairs)
                if verbose:
                    n_img = sum(len(r["images"]) for r in pairs)
                    print(f"{f[:44]:44s} [{fmt:11s}] -> {len(pairs):3d} pairs, {n_img:2d} images")
            except NotImplementedError as e:
                if verbose:
                    print(f"{f[:44]:44s} [SKIPPED]    {e}")
            # Mark processed (even SKIPPED/empty files, so a resume doesn't retry them)
            # and persist progress after each file.
            processed.add(rel)
            _save_checkpoint()
    if verbose:
        answered = sum(bool(r.get("answer")) for r in all_pairs)
        with_img = sum(bool(r["images"]) for r in all_pairs)
        print(f"\nTotal: {len(all_pairs)} pairs "
              f"({answered} with answers, {len(all_pairs)-answered} empty, {with_img} with images)")
    # Normalise to the curated output schema with sequential integer ids (1..N).
    return [to_output_record(r, i + 1) for i, r in enumerate(all_pairs)]


if __name__ == "__main__":
    import sys
    base = sys.argv[2] if len(sys.argv) > 2 else None
    records = ingest_dir(sys.argv[1] if len(sys.argv) > 1 else ".", local_image_base=base)
    # no JSON written; `records` is the in-memory result
