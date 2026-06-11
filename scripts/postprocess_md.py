"""Post-process converted Markdown files to fix known marker-pdf artifacts.

Two fixes are applied to every .md file under data/processed/:

1. Garbled LaTeX array blocks
   marker-pdf sometimes renders visual diagrams (arrows, network graphs) as
   $$\\begin{array}...\\end{array}$$ blocks filled almost entirely with arrow
   symbols (\\downarrow, \\rightarrow, etc.).  These are detected heuristically
   and replaced with a plain-text placeholder.

2. One-liner solution code dumps
   marker-pdf sometimes collapses multi-line Python solutions onto a single
   Markdown heading line, e.g.:
       # Solution: import numpy as np def foo(): x = 1 y = 2 return y
   These are detected, unescaped (\\_ → _, \\* → *), split back into
   individual statements using bracket-depth tracking, and wrapped in a
   fenced ```python block.

Usage:
    python scripts/postprocess_md.py
"""

import re
from pathlib import Path

PROCESSED_DIR = Path(__file__).parent.parent / "data" / "processed"


# ── Fix 1: garbled $$\\begin{array}…\\end{array}$$ blocks ────────────────────

_ARRAY_BLOCK_RE = re.compile(
    r'\$\$\s*\\begin\{array\}.*?(?:\\end\{array\}\s*)?\$\$',
    re.DOTALL,
)

_ARROW_TOKENS = frozenset(
    'downarrow uparrow leftarrow rightarrow to nearrow searrow '
    'nwarrow swarrow mapsto cdots vdots ldots dots'.split()
)


def _is_garbled_array(block: str) -> bool:
    inner = re.sub(r'\$\$\s*\\begin\{array\}\{[^}]*\}', '', block)
    inner = re.sub(r'\\end\{array\}\s*\$\$', '', inner)
    tokens = [t.lstrip('\\') for t in re.split(r'[\s&]+', inner) if t.strip('\\')]
    if not tokens:
        return True
    return sum(1 for t in tokens if t in _ARROW_TOKENS) / len(tokens) > 0.5


def fix_garbled_arrays(text: str) -> tuple[str, int]:
    count = 0

    def _sub(m: re.Match) -> str:
        nonlocal count
        if _is_garbled_array(m.group()):
            count += 1
            return '*[Diagram — see original PDF]*'
        return m.group()

    return _ARRAY_BLOCK_RE.sub(_sub, text), count


# ── Fix 2: one-liner solution code dumps ─────────────────────────────────────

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

# Matches bare method/attribute calls used as statements: foo.bar(), obj.sort()
_METHOD_CALL_RE = re.compile(r'^[a-zA-Z_]\w*(?:\.[a-zA-Z_]\w*)+\s*\(')


def _is_stmt_start(s: str) -> bool:
    if not s:
        return False
    for kw in _STMT_KWORDS:
        if s.startswith(kw):
            return True
    if _METHOD_CALL_RE.match(s):
        return True
    return bool(_ASSIGN_RE.match(s))


def _unescape(s: str) -> str:
    return s.replace(r'\_', '_').replace(r'\*', '*').replace(r'\[', '[').replace(r'\]', ']')


_BINARY_OPS = re.compile(r'^(?:[-+*/%|&^@]|//|\*\*|>>|<<|and|or|not|in)$')


def _split_by_depth(code: str) -> list[str]:
    """Split a flattened Python code string into statements using bracket tracking."""
    words = code.split(' ')
    stmts: list[str] = []
    buf: list[str] = []
    depth = 0
    in_comment = False  # True after '#' seen at depth 0

    for i, word in enumerate(words):
        depth += word.count('(') + word.count('[') + word.count('{')
        depth -= word.count(')') + word.count(']') + word.count('}')
        if depth < 0:
            depth = 0
        buf.append(word)

        if word == '#' and depth == 0:
            in_comment = True

        if depth == 0 and buf:
            # Never split inside a docstring (odd number of """ in buf → open docstring)
            if (sum(w.count('"""') for w in buf) % 2) != 0:
                continue

            last = buf[-1]
            # Trailing comma → inside a tuple/list, not at a statement boundary
            if last.endswith(','):
                continue
            # Bare assignment operator → RHS not yet consumed
            if last.endswith('=') and not last.endswith('=='):
                continue
            # Binary operator → mid-expression, RHS not yet consumed
            if _BINARY_OPS.match(last):
                continue
            # '#' just added — wait for the comment text before deciding to split
            if last == '#':
                continue

            tail = ' '.join(words[i + 1:]).lstrip()
            if in_comment:
                # Inside a comment: only split on a new '#' comment or a keyword stmt
                should_split = tail.startswith('# ') or any(
                    tail.startswith(kw) for kw in _STMT_KWORDS
                )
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
    """Split a flattened Python one-liner into readable lines."""
    # fall20-style: '## ' was used as explicit line-break markers in the PDF.
    # The text before the first Python keyword in each ##-part is the comment.
    if ' ## ' in raw:
        lines: list[str] = []
        _kw_re = re.compile(
            r'(?<!\w)(?=(?:import |from |def |class |return |if |for |while ))'
        )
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


def fix_oneliner_solutions(text: str) -> tuple[str, int]:
    count = 0
    lines = text.split('\n')
    out: list[str] = []
    i = 0

    while i < len(lines):
        line = lines[i]
        # Detect: optional heading hashes + "Solution:" + code content (≥80 chars)
        m = re.match(
            r'^(?:#+\s*)?Solution:\s+((?:import |from |def |class |return )\S.{80,})',
            line,
        )
        if m:
            raw = _unescape(m.group(1))

            # Absorb bare continuation lines that follow (e.g. lone `return T`).
            # Allow skipping one blank line so we still catch lines like
            #   # Solution: def foo(): ...
            #   (blank)
            #   return result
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
                # Stop at section headings like "7.3 Conv3D using fast NumPy..."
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


# ── Main ──────────────────────────────────────────────────────────────────────

def postprocess_file(path: Path) -> None:
    original = path.read_text(encoding='utf-8')
    text = original

    text, n_arr = fix_garbled_arrays(text)
    text, n_code = fix_oneliner_solutions(text)

    if text == original:
        print(f'  unchanged  {path.name}')
        return

    path.write_text(text, encoding='utf-8')
    parts = []
    if n_arr:
        parts.append(f'{n_arr} garbled array(s)')
    if n_code:
        parts.append(f'{n_code} code block(s)')
    print(f'  fixed  {path.name}: {", ".join(parts)}')


def main() -> None:
    md_files = sorted(PROCESSED_DIR.rglob('*.md'))
    if not md_files:
        print('No Markdown files found under data/processed/')
        return

    print(f'Post-processing {len(md_files)} file(s)...\n')
    for f in md_files:
        postprocess_file(f)
    print('\nDone.')


if __name__ == '__main__':
    main()
