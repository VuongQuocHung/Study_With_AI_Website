r"""Stage 2 — Post-process converted Markdown (MinerU output).

MinerU produces much cleaner LaTeX than marker-pdf, but edge cases still
slip through on complex exam PDFs. This stage applies these defensive fixes:

1. **Inline-math / HTML artifacts** — backtick-wrapped tags (`<br>` → <br>),
   OCR rendering of ≠ as "6=", bold **R** → ℝ.
   (Less common with MinerU, but still seen on scanned pages.)

1b. **Spaced-out LaTeX** — Marker OCRs math character-by-character and scatters
   spaces through it (X _ { \mathrm { t r a i n } }). Inside math delimiters we
   tighten sub/superscript binders and collapse text-mode command bodies back to
   X_{\mathrm{train}} so it renders.

1c. **Raw HTML tables** — Marker sometimes emits <html><body><table>…</table>
   blobs instead of Markdown; these are converted to GFM tables.

1d. **Exam page-break / footer junk** — trailing "# Extra Page 1/3 … # END OF
   PAPER" boilerplate is stripped before it concatenates onto the last answer.

2. **Encoding mojibake** — UTF-8 characters decoded as Latin-1 produce
   sequences like Î© → Ω, â¤ → ≤, â¢ → •, Â· → ·.
   Uses ftfy if installed; otherwise applies a targeted substitution table.

3. **Code-block line numbers** — PDFs that print line numbers in code listings
   cause converters to emit blocks where every line starts with its number:
       1 def foo():
       2     return 1
   These are detected (sequential ascending numbers, no un-numbered lines) and
   stripped so the blocks contain clean Python.

4. **Collapsed solution lines** — converters sometimes collapse a multi-line
   Python solution onto a single heading line; split back with bracket tracking.

Usage (normally invoked by run.py, but runnable standalone):
    python scripts/pipeline/02_postprocess_md.py                    # all folders
    python scripts/pipeline/02_postprocess_md.py --folder deep_learning
"""

import argparse
import re
from pathlib import Path

_DEFAULT_PROCESSED = Path(__file__).parent.parent.parent / "data" / "02_standardized"
PROCESSED_DIR = _DEFAULT_PROCESSED


# ── encoding-artifact repair ─────────────────────────────────────────────────
# Pairs are checked longest-first so no prefix is replaced before its longer
# sibling (e.g. Î© is replaced before the bare Î catch-all).
# Root cause: PDF text in UTF-8 was decoded as Latin-1 (or Windows-1252),
# turning multi-byte sequences into sequences of Latin-1 characters where the
# non-printable bytes are dropped or rendered as other glyphs.
_MOJIBAKE_MAP: list[tuple[str, str]] = [
    # ── Greek letters (CE xx UTF-8 → Î/Ï + Latin-1 glyph) ──────────────────
    ('Î©',  'Ω'),   # U+03A9  Omega      CE A9
    ('Î˜',  'Θ'),   # U+0398  Theta      CE 98 (Win-1252: 98 = ˜)
    ('Î»',  'λ'),   # U+03BB  lambda     CE BB
    ('Î±',  'α'),   # U+03B1  alpha      CE B1
    ('Î²',  'β'),   # U+03B2  beta       CE B2
    ('Î³',  'γ'),   # U+03B3  gamma      CE B3
    ('Î´',  'δ'),   # U+03B4  delta      CE B4
    ('Îµ',  'ε'),   # U+03B5  epsilon    CE B5
    ('Î¼',  'μ'),   # U+03BC  mu         CE BC
    ('Ï€',  'π'),   # U+03C0  pi         CF 80
    ('Ïƒ',  'σ'),   # U+03C3  sigma      CF 83
    ('Ï„',  'τ'),   # U+03C4  tau        CF 84
    # ── Arrows (Win-1252 mojibake; use \u escapes for curly-quote byte 0x92→U+2019) ──
    # U+2192 → : E2 86 92 → â (U+00E2) + † (U+2020, 0x86) + \u2019 (0x92)
    ("â†’",  '→'),   # right arrow
    # U+2190 ← : E2 86 90 → â + † + \u2018 (0x90 in Win-1252 = U+2018)
    ("â†‘",  '←'),   # left arrow
    # U+2191 ↑ : E2 86 91 → â + † + \u2018 variant
    ("â†‘",  '↑'),   # up arrow (same mojibake as ← — omit duplicate)
    # U+2193 ↓ : E2 86 93 → â + † + \u201c (0x93=U+201C)
    ("â†“",  '↓'),   # down arrow
    # U+2194 ↔ : E2 86 94 → â + † + \u201d (0x94=U+201D)
    ("â†”",  '↔'),   # left-right arrow
    # U+21D2 ⇒ : E2 87 92 → â + ‡ (U+2021, 0x87) + \u2019 (0x92)
    ("â‡’",  '⇒'),   # implies
    # U+21D4 ⇔ : E2 87 94 → â + ‡ + \u201d (0x94=U+201D)
    ("â‡”",  '⇔'),   # iff
    # ── Relational operators (E2 89 xx) ──────────────────────────────────────
    ('â‰¤',  '≤'),  # U+2264  ≤  (alternate: middle byte visible)
    ('â‰¥',  '≥'),  # U+2265  ≥
    ('â‰ ', '≠'),  # U+2260  ≠
    ('â‰ˆ',  '≈'),  # U+2248  ≈
    # ── Set / logic symbols (E2 88 xx) ───────────────────────────────────────
    ('âˆˆ',  '∈'),  # U+2208  element-of
    ('âˆ©',  '∩'),  # U+2229  intersection
    ('âˆª',  '∪'),  # U+222A  union
    ('âˆ€',  '∀'),  # U+2200  for-all
    ('âˆƒ',  '∃'),  # U+2203  there-exists
    ('âˆ‚',  '∂'),  # U+2202  partial derivative
    ('âˆž',  '∞'),  # U+221E  infinity
    ('âˆ',  '∑'),  # U+2211  summation (catch-all for âˆ prefix remainder)
    # ── Short E2 sequences (middle byte 0x80-0x8F dropped in Latin-1) ────────
    ('â¤',   '≤'),  # U+2264  ≤
    ('â¥',   '≥'),  # U+2265  ≥
    ('â¢',   '•'),  # U+2022  bullet
    # ── C2 sequences (always two printable Latin-1 chars) ────────────────────
    ('Â·',   '·'),  # U+00B7  middle dot  C2 B7
    ('Â ',   ' '),  # U+00A0 non-breaking space → keep as NBSP
    ('Ã—',   '×'),  # U+00D7  multiplication sign
    # ── Bare Î (Theta, CE 98 with 0x98 dropped in strict Latin-1) ───────────
    # Must come LAST — after all Î+x pairs are matched.
    ('Î',    'Θ'),  # U+0398  Theta
]

# ── code-block line-number stripping ─────────────────────────────────────────
_FENCED_CODE_RE = re.compile(r'```(\w*)\n(.*?)\n```', re.DOTALL)
_LINENUM_RE = re.compile(r'^(\d+) (.*)')


_STMT_KWORDS = (
    'import ', 'from ', 'def ', 'class ', 'return ', 'if ', 'elif ',
    'else:', 'for ', 'while ', 'try:', 'except ', 'finally:', 'with ',
    'yield ', 'raise ', 'assert ', 'pass', 'break', 'continue',
)

# [^\]]* instead of .*? avoids backtracking across multiple ] characters
# which would cause false matches on long method-chain expressions.
_ASSIGN_RE = re.compile(
    r'^[a-zA-Z_]\w*(?:\[[^\]]*\])?(?:\s*,\s*[a-zA-Z_]\w*(?:\[[^\]]*\])?)*\s*=\s*(?![=<>!])'
)
_METHOD_CALL_RE = re.compile(r'^[a-zA-Z_]\w*(?:\.[a-zA-Z_]\w*)+\s*\(')
_BINARY_OPS = re.compile(r'^(?:[-+*/%|&^@]|//|\*\*|>>|<<|and|or|not|in)$')


def _is_stmt_start(s: str) -> bool:
    if not s:
        return False
    if any(s.startswith(kw) for kw in _STMT_KWORDS):
        return True
    if _METHOD_CALL_RE.match(s):
        return True
    return bool(_ASSIGN_RE.match(s))


def _unescape(s: str) -> str:
    return s.replace(r'\_', '_').replace(r'\*', '*').replace(r'\[', '[').replace(r'\]', ']')


def _split_by_depth(code: str) -> list[str]:
    """Split a flattened Python code string into statements using bracket tracking."""
    words = code.split(' ')
    stmts: list[str] = []
    buf: list[str] = []
    depth = 0
    in_comment = False

    for i, word in enumerate(words):
        depth += word.count('(') + word.count('[') + word.count('{')
        depth -= word.count(')') + word.count(']') + word.count('}')
        if depth < 0:
            depth = 0
        buf.append(word)

        if word == '#' and depth == 0:
            in_comment = True

        if depth == 0 and buf:
            if (sum(w.count('"""') for w in buf) % 2) != 0:
                continue
            last = buf[-1]
            if last.endswith(','):
                continue
            if last.endswith('=') and not last.endswith('=='):
                continue
            if _BINARY_OPS.match(last):
                continue
            if last == '#':
                continue

            tail = ' '.join(words[i + 1:]).lstrip()
            if in_comment:
                should_split = tail.startswith('# ') or any(tail.startswith(kw) for kw in _STMT_KWORDS)
            else:
                should_split = _is_stmt_start(tail) or tail.startswith('# ')

            if should_split:
                stmts.append(' '.join(buf).strip())
                buf = []
                in_comment = False

    if buf:
        stmts.append(' '.join(buf).strip())
    return [s for s in stmts if s]


def _split_code(raw: str) -> str:
    if ' ## ' in raw:
        lines: list[str] = []
        _kw_re = re.compile(r'(?<!\w)(?=(?:import |from |def |class |return |if |for |while ))')
        for idx, chunk in enumerate(re.split(r' ## ', raw)):
            chunk = chunk.strip()
            if idx > 0:
                kw_m = _kw_re.search(chunk)
                if kw_m:
                    comment = chunk[:kw_m.start()].strip()
                    code_part = chunk[kw_m.start():]
                    if comment:
                        lines.append('# ' + comment)
                    lines.extend(_split_by_depth(code_part))
                else:
                    lines.append('# ' + chunk)
            else:
                lines.extend(_split_by_depth(chunk))
        return '\n'.join(l for l in lines if l)
    return '\n'.join(_split_by_depth(raw))


def fix_latex_artifacts(text: str) -> tuple[str, int]:
    """Repair the mechanical marker artifacts in inline math.

    These are the *unambiguous* fixes only:
      1. backtick-wrapped HTML tags: `<sup>`c`</sup>`  →  <sup>c</sup>
      2. OCR of ≠ as "6=" (scoped between word chars): i 6= k  →  i ≠ k
      3. bold R used for the reals: **R**  →  ℝ

    This does NOT reconstruct proper LaTeX (e.g. R<sup>K</sup>×D<sup>a</sup> is
    left as renderable HTML, not rewritten to $\\mathbb{R}^{K\\times D_a}$).
    That semantic repair is what marker's use_llm mode does at conversion time;
    run this only to salvage files already converted without it.
    """
    n = 0
    new = re.sub(r'`(</?(?:sup|sub|br|span)\b[^>`]*>)`', r'\1', text)
    n += len(re.findall(r'`(?:</?(?:sup|sub|br|span)\b[^>`]*>)`', text))
    text = new

    new = re.sub(r'(?<=\w) 6= (?=\w)', ' \u2260 ', text)
    n += text.count(' 6= ') - new.count(' 6= ')
    text = new

    new = re.sub(r'\*\*R\*\*', '\u211d', text)
    n += text.count('**R**') - new.count('**R**')
    text = new

    return text, n


# ── spaced-out LaTeX repair (inside math spans only) ─────────────────────────
# Marker's OCR scatters spaces through math it digitises character-by-character,
# e.g.  X _ { \mathrm { t r a i n } }  for  X_{\mathrm{train}} . The stray spaces
# are insignificant in math mode *except* inside text-mode commands (\mathrm,
# \text, ...), where "t r a i n" literally renders with gaps. We only touch
# content between math delimiters so prose underscores/carets are never affected.

# Text-mode commands whose braces render their contents verbatim — spaces there
# are visible, so they must be collapsed (genuine word breaks survive as `~`).
_TEXT_CMD = (r"mathrm|text|textrm|textbf|textit|textsf|texttt|mathbf|mathbb|"
             r"mathcal|mathsf|mathit|mathfrak|operatorname|boldsymbol|hbox|mbox")
_TEXTCMD_RE = re.compile(r"\\(" + _TEXT_CMD + r")\s*\{([^{}]*)\}")
# A math span: display $$...$$ first (may span lines), then inline $...$.
_DISPLAY_MATH_RE = re.compile(r"\$\$(.+?)\$\$", re.DOTALL)
_INLINE_MATH_RE  = re.compile(r"\$([^$\n]+?)\$")


def _collapse_text_cmd(m: re.Match) -> str:
    # Drop the OCR's intra-word spaces; `~` (and \,) carry real spacing.
    body = re.sub(r"\s+", "", m.group(2))
    return f"\\{m.group(1)}{{{body}}}"


def _tidy_math(span: str) -> str:
    """Tighten OCR spacing inside a single math span (delimiters stripped)."""
    # \mathrm { t r a i n }  ->  \mathrm{train}
    span = _TEXTCMD_RE.sub(_collapse_text_cmd, span)
    # X _ { ... }  /  a ^ { ... }  ->  X_{...} / a^{...}  (sub/superscript binders)
    span = re.sub(r"\s*([_^])\s*", r"\1", span)
    # tidy the inner edges of braces:  { CE }  ->  {CE}
    span = re.sub(r"\{[ \t]+", "{", span)
    span = re.sub(r"[ \t]+\}", "}", span)
    return span


def fix_spaced_latex(text: str) -> tuple[str, int]:
    """Repair Marker's space-scattered LaTeX inside `$...$` / `$$...$$` spans."""
    count = 0

    def _repl(delim: str):
        def _inner(m: re.Match) -> str:
            nonlocal count
            fixed = _tidy_math(m.group(1))
            if fixed != m.group(1):
                count += 1
            return f"{delim}{fixed}{delim}"
        return _inner

    text = _DISPLAY_MATH_RE.sub(_repl("$$"), text)
    text = _INLINE_MATH_RE.sub(_repl("$"), text)
    return text, count


# ── raw-HTML table → Markdown table ──────────────────────────────────────────
# Marker sometimes emits a scoresheet/architecture grid as a one-line
# <html><body><table>...</table></body></html> blob instead of a Markdown table,
# which then flows verbatim into the dataset. Normalise it to a GFM table.
_TABLE_RE = re.compile(r"<table[^>]*>(.*?)</table>", re.DOTALL | re.IGNORECASE)
_ROW_RE   = re.compile(r"<tr[^>]*>(.*?)</tr>", re.DOTALL | re.IGNORECASE)
_CELL_RE  = re.compile(r"<t[hd][^>]*>(.*?)</t[hd]>", re.DOTALL | re.IGNORECASE)


def _cell_text(raw: str) -> str:
    raw = re.sub(r"<[^>]+>", " ", raw)          # drop nested tags (<br>, <p>, ...)
    return re.sub(r"\s+", " ", raw).strip().replace("|", r"\|")


def html_tables_to_markdown(text: str) -> tuple[str, int]:
    # Drop the html/body wrappers Marker puts around the raw table.
    text = re.sub(r"</?(?:html|body)>", "", text, flags=re.IGNORECASE)
    count = 0

    def _repl(m: re.Match) -> str:
        nonlocal count
        rows = [[_cell_text(c) for c in _CELL_RE.findall(r)]
                for r in _ROW_RE.findall(m.group(1))]
        rows = [r for r in rows if r]
        if not rows:
            return m.group(0)
        ncol = max(len(r) for r in rows)
        rows = [r + [""] * (ncol - len(r)) for r in rows]   # pad ragged rows
        header = "| " + " | ".join(rows[0]) + " |"
        sep    = "| " + " | ".join(["---"] * ncol) + " |"
        body   = "\n".join("| " + " | ".join(r) + " |" for r in rows[1:])
        count += 1
        return "\n" + "\n".join(p for p in (header, sep, body) if p) + "\n"

    return _TABLE_RE.sub(_repl, text), count


# ── exam page-break / footer boilerplate stripping ───────────────────────────
# Scanned exam PDFs leak trailing scratch-page and end-of-paper markers
# (# Extra Page 1/3 ... # END OF PAPER) that Marker keeps as headings; left in,
# they concatenate onto the last answer. These lines never carry real content.
_BOILERPLATE_RE = re.compile(
    r"^[ \t]*#{1,6}[ \t]*(?:"
    r"extra\s+(?:question\s+)?page(?:s)?(?:\s*\d+\s*/\s*\d+)?"
    r"|end\s+of\s+(?:paper|exam|test)"
    r"|additional\s+(?:space|page|work)[^\n]*"
    r"|scratch\s+(?:page|paper|space|work)[^\n]*"
    r"|this\s+page\s+(?:is\s+)?(?:intentionally\s+)?(?:left\s+)?blank"
    r")[ \t]*$",
    re.IGNORECASE | re.MULTILINE,
)


def strip_exam_boilerplate(text: str) -> tuple[str, int]:
    """Drop page-break / end-of-paper heading lines leaked from the source PDF."""
    new, n = _BOILERPLATE_RE.subn("", text)
    if n:
        new = re.sub(r"\n{3,}", "\n\n", new)
    return new, n


def fix_encoding_artifacts(text: str) -> tuple[str, int]:
    """Repair UTF-8 characters that were decoded as Latin-1/Win-1252 (mojibake).

    Always applies _MOJIBAKE_MAP first: it handles the dropped-byte patterns
    (like â¢ → •) that ftfy cannot recover because the original byte is gone.
    ftfy runs afterwards as a secondary pass for anything the map doesn't cover.
    """
    n = 0
    for bad, good in _MOJIBAKE_MAP:
        if bad in text:
            n += text.count(bad)
            text = text.replace(bad, good)

    try:
        import ftfy
        fixed = ftfy.fix_text(text)
        extra = sum(1 for a, b in zip(text.split('\n'), fixed.split('\n')) if a != b)
        if extra:
            n += extra
            text = fixed
    except ImportError:
        pass

    return text, n


def _strip_numbered_body(body: str) -> tuple[str, bool]:
    """Strip leading line-numbers from a code-block body if all non-empty lines
    carry one and the numbers are strictly ascending."""
    lines = body.split('\n')
    stripped: list[str] = []
    nums: list[int] = []

    for line in lines:
        if not line.strip():
            stripped.append(line)
            continue
        m = _LINENUM_RE.match(line)
        if not m:
            return body, False   # un-numbered non-empty line → not a numbered block
        nums.append(int(m.group(1)))
        stripped.append(m.group(2))

    if not nums:
        return body, False
    # Numbers must be strictly ascending (gaps allowed for intentional omissions)
    if any(nums[i] >= nums[i + 1] for i in range(len(nums) - 1)):
        return body, False

    return '\n'.join(stripped), True


def strip_code_line_numbers(text: str) -> tuple[str, int]:
    """Remove PDF-sourced line numbers from fenced code blocks."""
    count = 0

    def _sub(m: re.Match) -> str:
        nonlocal count
        lang = m.group(1)
        body = m.group(2)
        stripped, changed = _strip_numbered_body(body)
        if changed:
            count += 1
        return f'```{lang}\n{stripped}\n```'

    return _FENCED_CODE_RE.sub(_sub, text), count


def fix_oneliner_solutions(text: str) -> tuple[str, int]:
    count = 0
    lines = text.split('\n')
    out: list[str] = []
    i = 0

    while i < len(lines):
        line = lines[i]
        m = re.match(
            r'^(?:#+\s*)?Solution:\s+((?:import |from |def |class |return )\S.{80,})',
            line,
        )
        if m:
            raw = _unescape(m.group(1))
            j = i + 1
            blank_seen = False
            while j < len(lines):
                stripped = lines[j].strip()
                if not stripped:
                    if blank_seen:
                        break
                    blank_seen = True
                    j += 1
                    continue
                if lines[j].startswith('#') or re.match(r'^\s*```', lines[j]):
                    break
                if re.match(r'^\d+\.\d*\s+[A-Za-z]', stripped):
                    break
                raw += ' ' + _unescape(stripped)
                blank_seen = False
                j += 1

            out.append('**Solution:**')
            out.append('```python')
            out.append(_split_code(raw))
            out.append('```')
            count += 1
            i = j
        else:
            out.append(line)
            i += 1

    return '\n'.join(out), count


def postprocess_file(path: Path) -> None:
    original = path.read_text(encoding='utf-8')
    text, n_enc    = fix_encoding_artifacts(original)  # mojibake first
    text, n_tex    = fix_latex_artifacts(text)
    text, n_math   = fix_spaced_latex(text)
    text, n_tbl    = html_tables_to_markdown(text)
    text, n_boil   = strip_exam_boilerplate(text)
    text, n_ln     = strip_code_line_numbers(text)
    text, n_code   = fix_oneliner_solutions(text)
    if text == original:
        print(f'  unchanged  {path.name}')
        return
    path.write_text(text, encoding='utf-8')
    parts = []
    if n_enc:
        parts.append(f'{n_enc} encoding artifact(s)')
    if n_tex:
        parts.append(f'{n_tex} latex artifact(s)')
    if n_math:
        parts.append(f'{n_math} math span(s) de-spaced')
    if n_tbl:
        parts.append(f'{n_tbl} HTML table(s) → Markdown')
    if n_boil:
        parts.append(f'{n_boil} boilerplate line(s) stripped')
    if n_ln:
        parts.append(f'{n_ln} code block(s) de-numbered')
    if n_code:
        parts.append(f'{n_code} solution block(s) reconstructed')
    print(f'  fixed  {path.name}: {", ".join(parts)}')


def main() -> None:
    parser = argparse.ArgumentParser(description="Stage 2: post-process converted Markdown.")
    parser.add_argument("--folder", default=None,
                        help="Only process this subfolder of data/processed (e.g. deep_learning). Default: all.")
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
    print(f'Post-processing {len(md_files)} file(s)...\n')
    for f in md_files:
        postprocess_file(f)
    print('\nStage 2 done.')


if __name__ == '__main__':
    main()