"""Stage 2 — Post-process converted Markdown to fix marker-pdf's artifacts.

NOTE: the old "garbled $$\\begin{array}$$ → placeholder" fix was removed.
Diagrams are now handled in 01_pdf_to_md.py, which crops the real figure from
the PDF (PyMuPDF) and injects it as an image instead of throwing it away. So
this file is now only responsible for the code-block + inline-math fixes.

marker-pdf sometimes collapses a multi-line Python solution onto a single
heading line, e.g.:
    # Solution: import numpy as np def foo(): x = 1 y = 2 return y
These are detected, unescaped (\\_ → _, \\* → *), split back into individual
statements using bracket-depth tracking, and wrapped in a fenced ```python block.

Usage (normally invoked by run.py, but runnable standalone):
    python scripts/02_postprocess_md.py                    # all folders
    python scripts/02_postprocess_md.py --folder deep_learning
"""

import argparse
import re
from pathlib import Path

_DEFAULT_PROCESSED = Path(__file__).parent.parent / "data" / "02_standardized"
PROCESSED_DIR = _DEFAULT_PROCESSED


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
    text, n_tex = fix_latex_artifacts(original)
    text, n_code = fix_oneliner_solutions(text)
    if text == original:
        print(f'  unchanged  {path.name}')
        return
    path.write_text(text, encoding='utf-8')
    parts = []
    if n_tex:
        parts.append(f'{n_tex} latex artifact(s)')
    if n_code:
        parts.append(f'{n_code} code block(s)')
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