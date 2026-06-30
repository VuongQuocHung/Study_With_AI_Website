"""Stage 2 model bake-off — run several cheap OpenAI models through the Q&A
extractor (lib/qa_ingest.parse_with_llm) and score each against a hand-curated
golden set.

For every candidate model we measure:
  - speed   : wall-clock seconds for the whole extraction
  - cost    : USD from the API token usage and a per-model price table
  - quality : precision / recall / F1 of extracted questions vs golden, plus
              points-exact accuracy and mean answer similarity on matched pairs

Outputs (under eval/data/):
  predictions/<model>.json   the extracted dataset for each model
  stage2_model_eval.md       the human-readable report
  stage2_model_eval.json     the raw metrics (machine-readable)

Usage:
  python eval/eval_stage2_models.py
  python eval/eval_stage2_models.py --models gpt-4o-mini gpt-4.1-nano
"""

import argparse
import json
import os
import sys
import time
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "lib"))
import qa_ingest  # noqa: E402

MOCK_DIR  = ROOT / "mock_data" / "02_standardized"
GOLDEN    = ROOT / "mock_data" / "golden_dataset.json"
OUT_DIR   = ROOT / "eval" / "data"
PRED_DIR  = OUT_DIR / "predictions"

# Cheap/fast OpenAI models to compare. (Reasoning 'mini'/'nano' tiers + the
# classic 4o-mini.) Models the key can't reach are reported as errors, not crashes.
DEFAULT_MODELS = ["gpt-4o-mini", "gpt-4.1-mini", "gpt-4.1-nano",
                  "gpt-5-mini", "gpt-5-nano"]

# List price, USD per 1M tokens (input, output). Approximate — update if OpenAI
# changes pricing; the report prints this table so the numbers are auditable.
PRICING = {
    "gpt-4o-mini":  (0.15, 0.60),
    "gpt-4.1-mini": (0.40, 1.60),
    "gpt-4.1-nano": (0.10, 0.40),
    "gpt-5-mini":   (0.25, 2.00),
    "gpt-5-nano":   (0.05, 0.40),
}

MATCH_THRESHOLD = 0.55  # min normalised-question similarity to call it the same Q


def _load_dotenv(path: Path = ROOT / ".env") -> None:
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def _norm(s: str) -> str:
    return " ".join("".join(c.lower() if c.isalnum() else " " for c in (s or "")).split())


def _sim(a: str, b: str) -> float:
    return SequenceMatcher(None, _norm(a), _norm(b)).ratio()


def match_records(gold: list, pred: list):
    """Greedy best-match each golden question to one predicted question.

    Returns (matches, unmatched_gold_idx, unmatched_pred_idx) where matches is a
    list of (gi, pj, question_similarity). Each predicted record is used at most
    once, so duplicate extractions don't get free credit.
    """
    pairs = []
    for gi, g in enumerate(gold):
        for pj, p in enumerate(pred):
            s = _sim(g.get("question", ""), p.get("question", ""))
            if s >= MATCH_THRESHOLD:
                pairs.append((s, gi, pj))
    pairs.sort(reverse=True)
    used_g, used_p, matches = set(), set(), []
    for s, gi, pj in pairs:
        if gi in used_g or pj in used_p:
            continue
        used_g.add(gi)
        used_p.add(pj)
        matches.append((gi, pj, s))
    um_g = [i for i in range(len(gold)) if i not in used_g]
    um_p = [j for j in range(len(pred)) if j not in used_p]
    return matches, um_g, um_p


def score(gold: list, pred: list) -> dict:
    matches, um_g, um_p = match_records(gold, pred)
    n_match = len(matches)
    precision = n_match / len(pred) if pred else 0.0
    recall = n_match / len(gold) if gold else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0

    pts_ok = ans_sims = qfmt_ok = topic_sims = 0.0
    for gi, pj, _ in matches:
        g, p = gold[gi], pred[pj]
        if g.get("points") == p.get("points"):
            pts_ok += 1
        ans_sims += _sim(g.get("answer", ""), p.get("answer", ""))
        topic_sims += _sim(g.get("topic", ""), p.get("topic", ""))
        if _norm(g.get("question_format", "")) == _norm(p.get("question_format", "")):
            qfmt_ok += 1
    d = max(n_match, 1)
    return {
        "n_pred": len(pred),
        "n_gold": len(gold),
        "n_match": n_match,
        "precision": round(precision, 3),
        "recall": round(recall, 3),
        "f1": round(f1, 3),
        "points_acc": round(pts_ok / d, 3),
        "answer_sim": round(ans_sims / d, 3),
        "topic_sim": round(topic_sims / d, 3),
        "qformat_acc": round(qfmt_ok / d, 3),
        "n_unmatched_pred": len(um_p),
        "n_missed_gold": len(um_g),
    }


def cost_usd(model: str, usage: dict) -> float | None:
    if model not in PRICING:
        return None
    pin, pout = PRICING[model]
    return round(usage["prompt_tokens"] / 1e6 * pin
                 + usage["completion_tokens"] / 1e6 * pout, 6)


def run_model(model: str, gold: list) -> dict:
    print(f"\n{'=' * 60}\n▶ {model}\n{'=' * 60}")
    qa_ingest.reset_usage()
    t0 = time.perf_counter()
    try:
        pred = qa_ingest.ingest_dir(
            str(MOCK_DIR), backend="openai", model=model, verbose=True,
            chunk_chars=8000, overlap_chars=800, temperature=0.2, max_retries=2)
    except Exception as e:  # noqa: BLE001
        return {"model": model, "error": f"{type(e).__name__}: {e}"}
    elapsed = round(time.perf_counter() - t0, 1)
    usage = dict(qa_ingest.USAGE)

    PRED_DIR.mkdir(parents=True, exist_ok=True)
    (PRED_DIR / f"{model}.json").write_text(
        json.dumps(pred, indent=2, ensure_ascii=False), encoding="utf-8")

    metrics = score(gold, pred)
    return {
        "model": model,
        "seconds": elapsed,
        "usage": usage,
        "cost_usd": cost_usd(model, usage),
        **metrics,
    }


def _per_model_notes(r: dict, ok: list) -> str:
    """Short flags comparing this model to the field (best-in-class + imbalances)."""
    notes = []
    def is_best(key, hi=True):
        vals = [x[key] for x in ok if x.get(key) is not None]
        return vals and (r[key] == (max(vals) if hi else min(vals)))
    if is_best("f1"):          notes.append("best F1")
    if is_best("precision"):   notes.append("best precision")
    if is_best("recall"):      notes.append("best recall")
    if is_best("points_acc"):  notes.append("best points acc")
    if r.get("cost_usd") is not None and is_best("cost_usd", hi=False):
        notes.append("cheapest")
    if is_best("seconds", hi=False): notes.append("fastest")
    # precision/recall imbalance: extracts little but accurately, or over-extracts
    if r["recall"] and r["precision"] - r["recall"] >= 0.15:
        notes.append("under-extracts (misses questions)")
    elif r["recall"] - r["precision"] >= 0.15:
        notes.append("over-extracts (extra/duplicate pairs)")
    return ", ".join(notes) or "—"


def write_report(results: list, gold: list) -> None:
    ok = [r for r in results if "error" not in r]
    ok.sort(key=lambda r: r["f1"], reverse=True)
    errs = [r for r in results if "error" in r]

    L = []
    L.append("# Stage 2 — Cheap OpenAI Model Bake-off\n")
    L.append(f"_Generated: {time.strftime('%Y-%m-%d %H:%M')}_\n")
    L.append(
        "Every candidate model ran the **same** Stage 2 extractor "
        "(`lib/qa_ingest.parse_with_llm`, backend `openai`, identical prompt and "
        "chunking) over the two MIT 6.830 exams in `mock_data/02_standardized/`, and "
        f"was scored against the {len(gold)}-record hand-curated "
        "`mock_data/golden_dataset.json`. Per-model extractions are saved under "
        "`eval/data/predictions/` so any number can be re-checked by hand.\n")

    if ok:
        best  = ok[0]
        prec  = max(ok, key=lambda r: r["precision"])
        rec   = max(ok, key=lambda r: r["recall"])
        cheap = min(ok, key=lambda r: (r["cost_usd"] if r["cost_usd"] is not None else 9e9))
        fast  = min(ok, key=lambda r: r["seconds"])
        pts   = max(ok, key=lambda r: r["points_acc"])
        L.append("## TL;DR — winner per dimension\n")
        L.append("| Dimension | Winner | Value |")
        L.append("|---|---|---|")
        L.append(f"| Overall quality (F1) | `{best['model']}` | {best['f1']} |")
        L.append(f"| Precision (few false extractions) | `{prec['model']}` | {prec['precision']} |")
        L.append(f"| Recall (catches most questions) | `{rec['model']}` | {rec['recall']} |")
        L.append(f"| Points accuracy | `{pts['model']}` | {pts['points_acc']} |")
        L.append(f"| Cheapest (this 2-file set) | `{cheap['model']}` | ${cheap['cost_usd']:.4f} |")
        L.append(f"| Fastest | `{fast['model']}` | {fast['seconds']}s |")
        L.append("")

    L.append("## Full comparison (all models, sorted by F1)\n")
    L.append("| Model | F1 | Precision | Recall | Pts acc | Ans sim | "
             "Topic sim | Qfmt acc | Pred (gold=%d) | Time (s) | Cost (USD) |"
             % len(gold))
    L.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for r in ok:
        cost = f"${r['cost_usd']:.4f}" if r["cost_usd"] is not None else "n/a"
        L.append(
            f"| `{r['model']}` | **{r['f1']}** | {r['precision']} | {r['recall']} | "
            f"{r['points_acc']} | {r['answer_sim']} | {r['topic_sim']} | "
            f"{r['qformat_acc']} | {r['n_pred']} | {r['seconds']} | {cost} |")
    L.append("")

    if errs:
        L.append("### Models that failed to run\n")
        for r in errs:
            L.append(f"- `{r['model']}` — {r['error']}")
        L.append("")

    # Cost projected to a realistic corpus so the tiny per-run figures are legible.
    L.append("## Speed & cost at scale\n")
    L.append("Extrapolated linearly from this run (2 exams). "
             "`$/1k questions` = run cost ÷ questions extracted × 1000; "
             "`min/1k` = run seconds ÷ questions × 1000 ÷ 60.\n")
    L.append("| Model | Questions extracted | Run time | Run cost | $/1k questions | min/1k questions |")
    L.append("|---|---|---|---|---|---|")
    for r in ok:
        n = max(r["n_pred"], 1)
        per1k = f"${r['cost_usd']/n*1000:.2f}" if r["cost_usd"] is not None else "n/a"
        min1k = r["seconds"] / n * 1000 / 60
        cost = f"${r['cost_usd']:.4f}" if r["cost_usd"] is not None else "n/a"
        L.append(f"| `{r['model']}` | {r['n_pred']} | {r['seconds']}s | {cost} | "
                 f"{per1k} | {min1k:.1f} |")
    L.append("")

    L.append("## Per-model verdict\n")
    for r in ok:
        cost = f"${r['cost_usd']:.4f}" if r["cost_usd"] is not None else "n/a"
        L.append(
            f"- **`{r['model']}`** — F1 {r['f1']} (P {r['precision']} / R {r['recall']}), "
            f"{r['n_pred']} extracted vs {len(gold)} gold, {r['seconds']}s, {cost}. "
            f"Points exact {r['points_acc']}, question_format match {r['qformat_acc']}. "
            f"_{_per_model_notes(r, ok)}._")
    L.append("")

    L.append("## Metric definitions\n")
    L.append(
        "- **Precision / Recall / F1** — a predicted question counts as correct when "
        "its normalised text matches a golden question with similarity "
        f"≥ {MATCH_THRESHOLD} (difflib ratio), each golden/predicted used at most once. "
        "Precision = correct ÷ predicted (penalises junk/duplicate pairs); "
        "Recall = correct ÷ golden (penalises missed questions); F1 is their harmonic mean.\n"
        "- **Pts acc** — of matched pairs, fraction whose `points` is exactly right.\n"
        "- **Ans sim / Topic sim** — mean text similarity (0–1) of the answer / topic on "
        "matched pairs. Absolute values run low because the golden answers are lightly "
        "paraphrased/cleaned, so read these as *relative* across models, not as a grade.\n"
        "- **Qfmt acc** — fraction of matched pairs whose `question_format` equals golden "
        "exactly. Golden uses fine-grained labels (e.g. `calculation_justification`), so "
        "this is a strict lower bound on usefulness.\n"
        "- **Cost** — `prompt_tokens·price_in + completion_tokens·price_out` from the "
        "actual API usage, at the list prices below.\n")

    L.append("## Token usage & price table\n")
    L.append("| Model | Prompt tok | Completion tok | API calls | $/1M in | $/1M out |")
    L.append("|---|---|---|---|---|---|")
    for r in ok:
        u = r["usage"]
        pin, pout = PRICING.get(r["model"], ("?", "?"))
        L.append(
            f"| `{r['model']}` | {u['prompt_tokens']} | {u['completion_tokens']} | "
            f"{u['calls']} | {pin} | {pout} |")
    L.append("\n_Prices are OpenAI list prices (USD per 1M tokens) at time of writing; "
             "update `PRICING` in `eval/eval_stage2_models.py` if they change._\n")

    if ok:
        L.append("## Recommendation\n")
        L.append(
            f"- **Best quality / default:** `{best['model']}` — top F1 ({best['f1']}) and, "
            f"notably, also one of the cheapest ({'$%.4f' % best['cost_usd']}) and "
            f"mid-pack on speed ({best['seconds']}s). It is the wired-in Stage 2 default.\n"
            f"- **Budget / highest throughput:** `{cheap['model']}` "
            f"(${cheap['cost_usd']:.4f}, {cheap['seconds']}s) — lower fidelity "
            f"(F1 {cheap['f1']}), use only when cost/latency dominate.\n"
            f"- **Note on the gpt-5 tier:** the reasoning models are markedly slower and "
            "pricier here without beating `gpt-4o-mini` on F1 — `gpt-5-nano` is precise "
            "(high precision / points acc) but under-extracts, hurting recall.\n")
        L.append(
            f"\nChange it per-run with `--stage2-model <name>`, or edit the default in "
            "`scripts/pipeline/run.py` / `scripts/pipeline/04_build_qa_dataset.py`.\n")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "stage2_model_eval.md").write_text("\n".join(L), encoding="utf-8")
    (OUT_DIR / "stage2_model_eval.json").write_text(
        json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\n✓ Report  → {OUT_DIR / 'stage2_model_eval.md'}")
    print(f"✓ Metrics → {OUT_DIR / 'stage2_model_eval.json'}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", default=DEFAULT_MODELS)
    ap.add_argument("--report-only", action="store_true",
                    help="Regenerate the .md report from the saved metrics JSON "
                         "(no API calls / no cost).")
    args = ap.parse_args()

    gold = json.loads(GOLDEN.read_text())

    if args.report_only:
        metrics = OUT_DIR / "stage2_model_eval.json"
        if not metrics.exists():
            sys.exit(f"✗ {metrics} not found — run the bake-off first.")
        write_report(json.loads(metrics.read_text()), gold)
        return

    _load_dotenv()
    if not os.environ.get("OPENAI_API_KEY"):
        sys.exit("✗ OPENAI_API_KEY not found in .env or environment.")

    print(f"Golden: {len(gold)} records   Models: {', '.join(args.models)}",
          flush=True)

    # Write the report after every model so a slow/killed run still leaves the
    # finished models' metrics + report on disk (reasoning models can be slow).
    results = []
    for m in args.models:
        results.append(run_model(m, gold))
        write_report(results, gold)

    print("\nSummary:")
    for r in sorted([x for x in results if "error" not in x],
                    key=lambda r: r["f1"], reverse=True):
        c = f"${r['cost_usd']:.4f}" if r["cost_usd"] is not None else "n/a"
        print(f"  {r['model']:14s} F1={r['f1']:.3f}  P={r['precision']:.3f} "
              f"R={r['recall']:.3f}  {r['seconds']:6.1f}s  {c}")
    for r in [x for x in results if "error" in x]:
        print(f"  {r['model']:14s} ERROR: {r['error']}")


if __name__ == "__main__":
    main()
