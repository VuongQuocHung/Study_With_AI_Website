"""Shared checkpoint / resume helper for the LLM-heavy pipeline stages.

Stages 2, 3 and 5 each make many LLM calls and can die mid-run (lost connection,
token/quota exhaustion). They write an incremental checkpoint file as they go; on the
next run this module decides whether to RESUME from that checkpoint or START OVER, and
loads/saves the checkpoint atomically so a crash mid-write can't corrupt it.

Usage sketch (inside a stage):

    import checkpoint
    ckpt = Path(outdir) / ".stageN_checkpoint.json"
    resume = checkpoint.resume_decision(ckpt, resume=args.resume,
                                        restart=args.restart, force=args.force,
                                        stage="3 — Normalize topics")
    state = checkpoint.load(ckpt) if resume else None
    ...                       # do work, calling checkpoint.save(ckpt, state) as you go
    checkpoint.clear(ckpt)    # on successful completion
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path


def load(path: str | Path) -> dict | None:
    """Return the checkpoint dict, or None if it's missing/unreadable."""
    p = Path(path)
    if not p.exists():
        return None
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return None


def save(path: str | Path, obj: dict) -> None:
    """Atomically write `obj` as JSON to `path` (temp file in the same dir + rename),
    so an interrupt during the write leaves the previous good checkpoint intact."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(p.parent), prefix=p.name + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False, indent=2)
        os.replace(tmp, p)  # atomic on the same filesystem
    except BaseException:
        # Best-effort cleanup of the temp file on any failure (incl. KeyboardInterrupt).
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def clear(path: str | Path) -> None:
    """Delete the checkpoint file if present (call after a stage finishes cleanly)."""
    Path(path).unlink(missing_ok=True)


def _done_count(state) -> int:
    """Best-effort 'how much is already done' for the resume prompt. Handles a
    top-level list checkpoint (e.g. Stage 5's labeled_llm.json) and the common
    list-valued keys our dict checkpoints use; falls back to 0."""
    if isinstance(state, list):
        return len(state)
    if not isinstance(state, dict):
        return 0
    for key in ("processed", "mapping", "pairs", "results"):
        val = state.get(key)
        if isinstance(val, (list, dict)):
            return len(val)
    return 0


def resume_decision(path: str | Path, *, resume: bool = False, restart: bool = False,
                    force: bool = False, stage: str = "") -> bool:
    """Decide whether to resume from the checkpoint at `path`.

    Precedence:
      * no checkpoint exists                  -> False (nothing to resume).
      * force or restart                      -> delete checkpoint, return False.
      * resume                                -> True.
      * interactive TTY                       -> prompt [R]esume / [S]tart over.
      * non-interactive (piped/scheduled run) -> default RESUME with a printed notice,
                                                 so a crashed run continues instead of
                                                 silently redoing everything or hanging
                                                 on a prompt nothing can answer.
    """
    state = load(path)
    if state is None:
        return False

    label = f"Stage {stage}" if stage else "Stage"
    if force or restart:
        clear(path)
        print(f"  ↻ {label}: discarding checkpoint, starting over.")
        return False
    if resume:
        print(f"  ⏯ {label}: resuming from checkpoint ({_done_count(state)} already done).")
        return True

    done = _done_count(state)
    if sys.stdin.isatty():
        prompt = (f"\n  ⏸ {label}: checkpoint found ({done} already done). "
                  "[R]esume or [S]tart over? [R/s]: ")
        while True:
            choice = input(prompt).strip().lower()
            if choice in ("", "r", "resume"):
                return True
            if choice in ("s", "start", "start over", "restart"):
                clear(path)
                print(f"  ↻ {label}: discarding checkpoint, starting over.")
                return False
            prompt = "  Please enter R (resume) or S (start over): "

    # Non-interactive: continue where we left off rather than block or redo.
    print(f"  ⏯ {label}: checkpoint found ({done} done), non-interactive run — "
          "resuming. Pass --restart/--force to start over.")
    return True
