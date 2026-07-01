#!/usr/bin/env python3
"""Stage 3 — Normalize topic / sub_topic onto a curated taxonomy.

Stage 2 lets a cheap LLM (gpt-4o-mini) predict `topic` / `sub_topic` free-form, so
the aggregated dataset ends up with many near-duplicate labels (e.g. "Adaptive Query
Processing", "Dynamic Query Optimization", "Query Optimization" are all really the
same Database / Query-Optimization bucket).

This stage maps every record's free-form `(topic, sub_topic)` onto a **fixed,
curated taxonomy** of four top-level topics, each with a closed set of canonical
sub_topics (see `TAXONOMY`). An LLM does the mapping; to keep it cheap we map each
distinct `(course, topic, sub_topic)` triple once and apply the result to every
record that shares it.

The original values are preserved as `topic_raw` / `sub_topic_raw` for auditing.

The model also reports a labeling probability per assignment: `topic_confidence` and
`sub_topic_confidence` (each in [0, 1]), plus `label_confidence` = min(the two) used
as the gate. Records are split on a threshold (default 0.8) into two files:
    dataset_qa_normalized.json      label_confidence >= threshold  (feeds Stage 4)
    dataset_qa_low_confidence.json  label_confidence <  threshold  (review)

Extraction reuses `lib/qa_ingest.py` (`_llm_complete`, `_extract_trailing_json`), so
the backend contract matches Stage 2: default `openai` + `gpt-4o-mini` (key from
`.env`, no GPU); `--backend ollama` for a local model; `--backend mock` for a
no-network dry run.

`run.py` drives this as Stage 3; this script is the standalone twin for quick
iteration / inspection.

Usage:
    python scripts/pipeline/05_normalize_topics.py
    python scripts/pipeline/05_normalize_topics.py --model gpt-4.1-mini --min-confidence 0.8
    python scripts/pipeline/05_normalize_topics.py --backend mock --no-save
"""

import argparse
import json
import os
import sys
from collections import Counter
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
ROOT = SCRIPTS_DIR.parent.parent   # scripts/pipeline/ → repo root
sys.path.insert(0, str(ROOT / "lib"))
import qa_ingest  # noqa: E402
import checkpoint  # noqa: E402  — shared resume/checkpoint helper

# Mapping checkpoint: distinct (course, topic, sub_topic) triples mapped so far are
# persisted here after every LLM batch, so a run killed mid-stage can resume instead
# of re-mapping everything. Lives next to the outputs in 04_normalized/.
CHECKPOINT_NAME = ".stage3_mapping_checkpoint.json"

DEFAULT_INPUT  = ROOT / "data" / "exams" / "03_aggregated" / "dataset_qa_all.json"
DEFAULT_OUTDIR = ROOT / "data" / "exams" / "04_normalized"
# Split outputs: records whose label_confidence clears the threshold vs. those below.
CONFIDENT_NAME      = "dataset_qa_normalized.json"        # >= threshold → feeds Stage 4
LOW_CONFIDENCE_NAME = "dataset_qa_low_confidence.json"    # < threshold → review
# Records whose sub_topic_confidence alone is below the threshold (regardless of the
# joint label_confidence gate). This isolates likely TAXONOMY GAPS — the top-level
# topic may be certain while the sub_topic is a stretch — so you can decide whether to
# add/refine sub_topics rather than just re-review individual records.
SUBTOPIC_REVIEW_NAME = "dataset_qa_subtopic_review.json"
DEFAULT_MIN_CONFIDENCE = 0.7

# ---------------------------------------------------------------------------
# Curated taxonomy — the closed vocabulary every record is mapped into.
# Four top-level topics, each with a fixed list of canonical sub_topics.
# Edit this dict to grow/refine the taxonomy.
# ---------------------------------------------------------------------------
TAXONOMY: dict[str, list[str]] = {
    "Database": [
        "Relational Model & SQL",
        "Relational Algebra & Calculus",
        "Query Optimization",
        "Query Execution & Join Algorithms",
        "Indexing",
        "Concurrency Control",
        "Transactions & Recovery",
        "Schema Design & Normalization",
        "Storage & File Organization",
        "Buffer & Cache Management",
        "Distributed Databases",
        "Data Warehousing & OLAP",
        "NoSQL & Non-Relational Systems",
        "Other"
    ],
    "Operating System": [
        "Processes & Threads",
        "CPU Scheduling",
        "Synchronization",
        "Deadlocks",
        "Inter-Process Communication",
        "Memory Management & Virtual Memory",
        "File Systems",
        "I/O & Devices",
        "Interrupts & System Calls",
        "Protection & Security",
        "Virtualization",
        "Kernel Architecture & Boot",
        "Other"
    ],
    "Algorithms & Data Structures": [
        "Sorting & Searching",
        "Hashing",
        "Trees & Balanced Trees",
        "Heaps & Priority Queues",
        "Graph Algorithms",
        "Dynamic Programming",
        "Greedy Algorithms",
        "Divide & Conquer",
        "Backtracking & Branch and Bound",
        "String Algorithms",
        "Complexity Analysis",
        "NP-Completeness & Reductions",
        "Core Data Structures",
        "Other"
    ],
    "Computer Networks": [
        "Network Models & Layering",
        "Physical Layer & Encoding",
        "Link & Wireless",
        "Switching & Bridging",
        "Network Addressing & IP",
        "Routing",
        "Transport (TCP/UDP)",
        "Congestion & Flow Control",
        "Application Protocols",
        "DNS & Naming",
        "Quality of Service",
        "Network Security",
        "Other"
    ],
}

BATCH_SIZE = 40  # distinct triples per LLM call


def _load_dotenv(path: Path = ROOT / ".env") -> None:
    """Minimal .env loader so backend='openai' finds OPENAI_API_KEY/OPENAI_BASE_URL."""
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def _taxonomy_block() -> str:
    """Render TAXONOMY as a readable list for the prompt."""
    lines = []
    for topic, subs in TAXONOMY.items():
        lines.append(f"- {topic}:")
        for s in subs:
            lines.append(f"    - {s}")
    return "\n".join(lines)


def _build_messages(triples: list[tuple]) -> list[dict]:
    """One chat request that maps a batch of (course, topic, sub_topic) triples."""
    numbered = "\n".join(
        f'{i}. course="{c}"  topic="{t}"  sub_topic="{s}"'
        for i, (c, t, s) in enumerate(triples)
    )
    system = (
        "You normalize free-form exam-question labels onto a FIXED taxonomy. "
        "You must pick, for each input item, exactly one top-level topic and one "
        "sub_topic, both copied VERBATIM from the taxonomy below. Never invent new "
        "labels. Use the `course` only as a hint for the top-level topic. For each "
        "assignment also report your confidence as a probability in [0, 1]: a "
        "topic_confidence (how sure you are of the top-level topic) and a "
        "sub_topic_confidence (how sure you are of the specific sub_topic). Use high "
        "values (>=0.9) for clear matches and low values (<0.5) when the mapping is a "
        "stretch or the original label is ambiguous."
    )
    user = (
        f"TAXONOMY (topic -> allowed sub_topics):\n{_taxonomy_block()}\n\n"
        f"Map each of the following {len(triples)} items to the closest taxonomy "
        "entry. The original topic/sub_topic may be worded differently — choose the "
        "best matching canonical topic and sub_topic.\n\n"
        f"ITEMS:\n{numbered}\n\n"
        'Reply with ONLY a JSON array, one object per item, in the same order:\n'
        '[{"index": 0, "topic": "<one of the taxonomy topics>", '
        '"sub_topic": "<one of that topic\'s sub_topics>", '
        '"topic_confidence": 0.0, "sub_topic_confidence": 0.0}, ...]'
    )
    return [{"role": "system", "content": system},
            {"role": "user", "content": user}]


# Case-insensitive lookup tables for validating/snapping model output.
_TOPIC_BY_LOWER = {t.lower(): t for t in TAXONOMY}
_SUB_BY_LOWER = {t: {s.lower(): s for s in subs} for t, subs in TAXONOMY.items()}


def _to_prob(value) -> float:
    """Parse a model-reported confidence into a float in [0, 1]; 0.0 if unusable."""
    try:
        p = float(value)
    except (TypeError, ValueError):
        return 0.0
    return min(1.0, max(0.0, p))


def _coerce(topic: str, sub_topic: str, topic_conf, sub_conf,
            course_hint: str) -> tuple[str, str, float, float, bool]:
    """Snap a model-returned (topic, sub_topic) + confidences to the taxonomy.

    Returns (topic, sub_topic, topic_confidence, sub_topic_confidence, ok). `ok` is
    False when we had to fall back because the model returned something outside the
    taxonomy — in that case the corresponding confidence is forced to 0.0, since a
    snapped-to-default label is not something the model actually vouched for.
    """
    ok = True
    t_conf = _to_prob(topic_conf)
    s_conf = _to_prob(sub_conf)

    canon_topic = _TOPIC_BY_LOWER.get(str(topic).strip().lower())
    if canon_topic is None:
        ok = False
        t_conf = 0.0
        # Fall back to a course-keyword guess, else the first taxonomy topic.
        c = (course_hint or "").lower()
        if "network" in c:
            canon_topic = "Computer Networks"
        elif "operating" in c or "os" in c:
            canon_topic = "Operating System"
        elif "algorithm" in c or "data structure" in c:
            canon_topic = "Algorithms & Data Structures"
        elif "database" in c or "data systems" in c:
            canon_topic = "Database"
        else:
            canon_topic = next(iter(TAXONOMY))

    canon_sub = _SUB_BY_LOWER[canon_topic].get(str(sub_topic).strip().lower())
    if canon_sub is None:
        ok = False
        s_conf = 0.0
        canon_sub = TAXONOMY[canon_topic][0]  # safe default within the topic
    return canon_topic, canon_sub, t_conf, s_conf, ok


def build_mapping(triples: list[tuple], *, backend: str, model: str,
                  host: str, verbose: bool = False,
                  checkpoint_path=None, resume: bool = False) -> dict[tuple, tuple]:
    """Map each distinct (course, topic, sub_topic) triple -> (topic, sub_topic).

    When `checkpoint_path` is set, the mapping built so far is saved after EVERY batch
    and (when `resume`) reloaded on entry so already-mapped triples are skipped — a
    run interrupted by a dropped connection or token exhaustion picks up mid-list."""
    mapping: dict[tuple, tuple] = {}
    if checkpoint_path and resume:
        state = checkpoint.load(checkpoint_path)
        if state:
            # Checkpoint stores [ [triple_list], [value_list] ] pairs (JSON has no tuples).
            mapping = {tuple(k): tuple(v) for k, v in state.get("mapping", [])}
            if verbose:
                print(f"  ⏯ Stage 3: resuming — {len(mapping)} triple(s) already mapped")

    def _save_checkpoint():
        if checkpoint_path:
            checkpoint.save(checkpoint_path,
                            {"mapping": [[list(k), list(v)] for k, v in mapping.items()]})

    # Only call the LLM for triples we haven't mapped yet (resume skips the rest).
    todo = [t for t in triples if t not in mapping]
    for start in range(0, len(todo), BATCH_SIZE):
        batch = todo[start:start + BATCH_SIZE]
        messages = _build_messages(batch)
        raw = qa_ingest._llm_complete(
            messages, backend=backend, model=model, host=host,
            temperature=0.0, num_predict=4096)
        try:
            items = qa_ingest._extract_trailing_json(raw)
        except ValueError as e:
            sys.exit(f"✗ Could not parse model reply as JSON: {e}\n--- reply ---\n{raw[:800]}")
        by_index = {it.get("index"): it for it in items if isinstance(it, dict)}
        for i, triple in enumerate(batch):
            it = by_index.get(i, {})
            topic, sub, t_conf, s_conf, ok = _coerce(
                it.get("topic", ""), it.get("sub_topic", ""),
                it.get("topic_confidence"), it.get("sub_topic_confidence"), triple[0])
            mapping[triple] = (topic, sub, t_conf, s_conf)
            if verbose and not ok:
                print(f"  ⚠ fallback for {triple} -> ({topic}, {sub})")
        _save_checkpoint()  # persist after every batch so progress survives a crash
    return mapping


def normalize_records(records: list[dict], *, backend: str, model: str,
                      host: str, verbose: bool = False,
                      checkpoint_path=None, resume: bool = False) -> list[dict]:
    """Rewrite topic/sub_topic on every record using an LLM mapping of distinct triples."""
    triples = sorted({
        (str((r.get("source_origin") or {}).get("course") or ""),
         str(r.get("topic") or ""),
         str(r.get("sub_topic") or ""))
        for r in records
    })
    if verbose:
        print(f"  {len(records)} records → {len(triples)} distinct (course, topic, sub_topic) triples")

    mapping = build_mapping(triples, backend=backend, model=model, host=host,
                            verbose=verbose, checkpoint_path=checkpoint_path, resume=resume)

    out = []
    for r in records:
        key = (str((r.get("source_origin") or {}).get("course") or ""),
               str(r.get("topic") or ""),
               str(r.get("sub_topic") or ""))
        topic, sub, t_conf, s_conf = mapping[key]
        rec = dict(r)
        rec["topic_raw"] = r.get("topic")
        rec["sub_topic_raw"] = r.get("sub_topic")
        rec["topic"] = topic
        rec["sub_topic"] = sub
        rec["topic_confidence"] = round(t_conf, 4)
        rec["sub_topic_confidence"] = round(s_conf, 4)
        # One gate for the split: the assignment is only as trustworthy as its
        # weakest part (a confident topic with a shaky sub_topic still needs review).
        rec["label_confidence"] = round(min(t_conf, s_conf), 4)
        out.append(rec)
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description="Stage 3 — normalize topic/sub_topic onto a curated taxonomy.")
    ap.add_argument("--input", type=Path, default=DEFAULT_INPUT,
                    help=f"Aggregated Q&A JSON from Stage 2 (default: {DEFAULT_INPUT}).")
    ap.add_argument("--outdir", type=Path, default=DEFAULT_OUTDIR,
                    help=f"Directory to write the split JSON files into (default: {DEFAULT_OUTDIR}).")
    ap.add_argument("--backend", choices=["openai", "ollama", "mock"], default="openai",
                    help="LLM backend for the mapping (default: openai).")
    ap.add_argument("--model", default=None,
                    help="Model name (default gpt-4o-mini for openai, deepseek-r1:8b for ollama).")
    ap.add_argument("--ollama-host", default="http://localhost:11434",
                    help="Ollama server URL (when --backend ollama).")
    ap.add_argument("--min-confidence", type=float, default=DEFAULT_MIN_CONFIDENCE,
                    help=f"label_confidence cutoff for the confident split (default: {DEFAULT_MIN_CONFIDENCE}).")
    ap.add_argument("--no-save", action="store_true",
                    help="Run and summarise but don't write the JSON files.")
    ap.add_argument("--resume", action="store_true",
                    help="Resume from the mapping checkpoint without prompting.")
    ap.add_argument("--restart", action="store_true",
                    help="Discard any mapping checkpoint and start over.")
    ap.add_argument("--force", action="store_true",
                    help="Alias for --restart: ignore the checkpoint and re-map everything.")
    args = ap.parse_args()

    model = args.model or ("gpt-4o-mini" if args.backend == "openai" else "deepseek-r1:8b")

    _load_dotenv()
    if args.backend == "openai" and not os.environ.get("OPENAI_API_KEY"):
        sys.exit("✗ backend 'openai' needs OPENAI_API_KEY — put it in .env or the environment.")

    if not args.input.exists():
        sys.exit(f"✗ Input not found: {args.input}\n  Run Stage 2 first to build the aggregated JSON.")

    with open(args.input, "r", encoding="utf-8") as f:
        records = json.load(f)
    if not isinstance(records, list):
        sys.exit("✗ Expected the top-level JSON to be a list of records.")

    print(f"Normalizing: {args.input}   backend={args.backend}  model={model}")
    before_t = len(set(r.get("topic") for r in records))
    before_s = len(set(r.get("sub_topic") for r in records))

    # Resume decision: prompt (or honour flags) if a mapping checkpoint is present.
    ckpt_path = args.outdir / CHECKPOINT_NAME
    resume = checkpoint.resume_decision(
        ckpt_path, resume=args.resume, restart=args.restart, force=args.force,
        stage="3 — Normalize topics")

    normalized = normalize_records(records, backend=args.backend, model=model,
                                   host=args.ollama_host, verbose=True,
                                   checkpoint_path=ckpt_path, resume=resume)

    after_t = len(set(r.get("topic") for r in normalized))
    after_s = len(set(r.get("sub_topic") for r in normalized))
    print(f"\ndistinct topics    : {before_t} → {after_t}")
    print(f"distinct sub_topics: {before_s} → {after_s}")
    print("topic distribution :", dict(Counter(r["topic"] for r in normalized)))

    # Split on the joint label_confidence at the threshold.
    thresh = args.min_confidence
    confident = [r for r in normalized if r["label_confidence"] >= thresh]
    low_conf  = [r for r in normalized if r["label_confidence"] < thresh]
    # Side view: records the model was unsure about at the SUB_TOPIC level specifically
    # (topic may be fine). These flag where the taxonomy likely needs a new sub_topic.
    subtopic_review = [r for r in normalized if r["sub_topic_confidence"] < thresh]
    print(f"\nconfidence threshold: {thresh}")
    print(f"  confident (≥ {thresh}): {len(confident)}")
    print(f"  low-confidence (< {thresh}): {len(low_conf)}")
    print(f"  sub_topic-review (sub_topic_confidence < {thresh}): {len(subtopic_review)}")
    for r in confident[:2]:
        print("\n" + json.dumps(r, ensure_ascii=False, indent=2)[:700], "\n---")

    if args.no_save:
        print(f"\n(--no-save) {len(normalized)} records held in memory, not written.")
        return

    args.outdir.mkdir(parents=True, exist_ok=True)
    confident_path = args.outdir / CONFIDENT_NAME
    low_conf_path  = args.outdir / LOW_CONFIDENCE_NAME
    subtopic_path  = args.outdir / SUBTOPIC_REVIEW_NAME
    with open(confident_path, "w", encoding="utf-8") as f:
        json.dump(confident, f, ensure_ascii=False, indent=2)
    with open(low_conf_path, "w", encoding="utf-8") as f:
        json.dump(low_conf, f, ensure_ascii=False, indent=2)
    with open(subtopic_path, "w", encoding="utf-8") as f:
        json.dump(subtopic_review, f, ensure_ascii=False, indent=2)
    print(f"\n✓ Saved {len(confident)} confident records → {confident_path}")
    print(f"✓ Saved {len(low_conf)} low-confidence records → {low_conf_path}")
    print(f"✓ Saved {len(subtopic_review)} sub_topic-review records → {subtopic_path}")

    # Stage finished cleanly — the checkpoint is no longer needed.
    checkpoint.clear(ckpt_path)


if __name__ == "__main__":
    main()
