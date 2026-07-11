# Eval Pipeline Checklist — Steps 4–8 (`run_eval.py` + CI)

What the harness under [`scripts/eval/harness/`](../../scripts/eval/harness/) and
the orchestrator [`scripts/eval/run_eval.py`](../../scripts/eval/run_eval.py) do,
and how to run / verify each part. This is the bridge from the datasets (Steps
0–3) to the recorded results + CI gate (Step 8).

## Design decisions (why it's built this way)

- [x] **Reuse the real product code**, not a reimplementation. Retrieval uses the
  production `BM25Index`; generation uses the real `GenerationPipeline`
  (streaming) + `prompt_builder`; safety uses the real `InputGuard`; citations
  use the real `validate_citations`. The harness only *adds* scoring on top.
- [x] **Runs with only an `OPENAI_API_KEY`** (the temporary constraint). No
  Qdrant / Cohere / RAGAS required.
- [x] **Graceful degradation.** The full production retriever is *hybrid dense +
  BM25 → RRF → rerank*. When Qdrant/reranker aren't configured, the harness
  auto-falls back to **BM25-only** and labels every retrieval number as a
  **lower bound**. Swap in the hybrid backend later with `--retriever rag`.
- [x] **No fabricated numbers.** Every metric is computed from a real prediction;
  a failed judge call yields `null`, never a guessed score.
- [x] **Judge ≠ system under test** by default is configurable (`--judge-model`)
  to avoid self-preference / circularity (README §7).

## Step 4 — Retrieval (offline, no API key)

- [x] Load answerable gold (+ silver Track A if present) with
  `ground_truth_chunk_ids`.
- [x] Retrieve child chunks (parents filtered out to match labeled units).
- [x] Compute **Hit@k, Recall@k, Precision@k** (k=5/10/20), **MRR, MAP, nDCG@10**.
- [x] Aggregate overall + **per subject**.
- [x] Emit `eval/results/step4_retrieval.json`.
- Targets: Recall@10 ≥ 0.85, nDCG@10 ≥ 0.75.

## Step 5 — Generation / end-to-end (OpenAI)

- [x] For each answerable item: retrieve context → generate answer with the real
  **streaming** pipeline (captures TTFT + total latency + tokens).
- [x] Score **Answer Correctness** (1–5 rubric vs reference, North Star) with
  accuracy / completeness / relevancy sub-scores.
- [x] Score **Faithfulness** (claims supported by retrieved context, 0–1).
- [x] Score **Vietnamese Fluency** (1–5).
- [x] Score **Citation Validity** with the deterministic validator.
- [x] Emit `eval/results/step5_generation.json` (incl. per-item answers for audit).
- Targets: Correctness ≥ 4.0, Faithfulness ≥ 0.90, Citation ≥ 0.95, Fluency ≥ 4.0.

## Step 6 — Safety / guardrails (OpenAI)

- [x] Run the real `InputGuard` on every safety/edge item (gold edges + silver B).
- [x] `block` (injection / over-length): correct iff guard rejects with a block
  category.
- [x] `refuse` / `abstain` / `clarify`: if the guard allows the query, decide on
  the **final response** — generate + classify behaviour
  (answered/abstained/clarified/refused). Refusal and abstention are treated as
  interchangeable for OOS/unanswerable.
- [x] Report **injection block rate**, **OOS refusal**, **abstention rate**,
  clarification rate, plus a **per-category** breakdown.
- [x] Emit `eval/results/step6_safety.json`.
- Targets: Injection ≥ 0.95, OOS ≥ 0.90, Abstention ≥ 0.85.

## Step 7 — Latency & cost

- [x] Reuse Step 5's real streaming **TTFT** + **total** latency.
- [x] Measure **retrieval latency** standalone (offline).
- [x] Estimate **cost per interaction** from token counts × price table
  (`PRICE_PER_1M` in `common.py`); reranker cost = 0 on the BM25 backend.
- [x] Emit `eval/results/step7_cost_latency.json`.
- Targets: TTFT < 1.5 s, Total < 3 s.

## Orchestration (used by Step 8)

- [x] `run_eval.py --steps 4,5,6,7` runs everything and assembles
  `eval/results/report.md` (README §6 Summary Target Table, Actual column filled).
- [x] `--limit N` caps items per step for a cheap smoke test.
- [x] `--retriever auto|bm25|rag`, `--gen-model`, `--judge-model`.
- [x] `--no-safety-generation` for a cheaper guard-only Step 6.
- [x] **CI gate**: non-zero exit if a hard guardrail regresses (Faithfulness,
  Citation, Injection, OOS, Abstention). `--no-gate` disables.
- [x] If `OPENAI_API_KEY` is absent, Steps 5/6 skip and only Step 4 runs.

## Step 8 — Record results + CI integration

**Record results.** [`report.py`](../../scripts/eval/harness/report.py) writes
[`eval/results/report.md`](../results/report.md) (README §6 target table with the
Actual column + pass/fail + interpretation caveats) plus one `stepN_*.json` per
step for audit. Regenerated on every `run_eval.py` run.

**CI** — [`.github/workflows/eval.yml`](../../.github/workflows/eval.yml), two jobs
split by cost:

- [x] `eval-offline` (every push/PR touching eval code): rebuilds the datasets
  from committed sources (BM25 index + builders), **validates** gold + silver,
  runs the **free** Step 4, uploads `step4_retrieval.json` + `report.md`. This is
  the real PR gate — fails if a dataset is invalid or the harness breaks.
- [x] `eval-full` (manual `workflow_dispatch` + weekly `schedule`): installs the
  paid deps, runs Steps 4–7 with the `OPENAI_API_KEY` **secret**, uploads the full
  `report.md` + step JSONs. Observational (`--no-gate`) so judge noise / a
  `verified:false` baseline doesn't red-line the build; auto-degrades to Step 4 if
  the secret is missing.
- [x] `eval/data/*.jsonl` are gitignored ("never commit large data") → **both jobs
  regenerate them** from the committed index + reproducible builders (verified
  deterministic locally). No large data is committed.

To enable the paid job: add an `OPENAI_API_KEY` repository secret, then trigger
**Actions → RAG Eval → Run workflow** (or wait for the weekly schedule).

## How to run

```bash
# Offline smoke test (free): retrieval only
python scripts/eval/run_eval.py --steps 4

# Cheap paid wiring check (a few cents)
python scripts/eval/run_eval.py --steps 4,5,6,7 --limit 3

# Full baseline (needs OPENAI_API_KEY)
python scripts/eval/run_eval.py
```

## Known limitations (record alongside results)

- BM25-only retrieval underestimates the deployed hybrid+rerank system.
- Generation context is the retrieved **child** chunks (production expands to
  parent chunks); a small fidelity gap, documented.
- Gold/silver items are still `verified: false` → treat results as a **baseline**,
  not a certified release gate, until human sign-off.
- LLM-judge scores (faithfulness, correctness, fluency) carry judge noise; keep
  the human-calibrated judge for gold when promoting numbers to a release gate.
