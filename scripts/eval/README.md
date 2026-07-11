# scripts/eval — RAG evaluation scripts

Scripts for the evaluation harness. They operate on data under `../../eval/`
(repo-relative paths are resolved automatically, so run them from anywhere).

| Script | Purpose |
|--------|---------|
| `export_corpus_snapshot.py` | Freeze the built BM25 index → `eval/data/corpus_snapshot.jsonl` (Step 1) |
| `label_helper.py` | Retrieval-assisted labeling: BM25 search over the snapshot to find candidate child chunks (`--query`, `--subject`, `--batch`, `--parent`, `--min-chars`) |
| `build_gold_seed.py` | Reproducible source of the unified gold seed → regenerates `eval/data/gold_seed.jsonl` (Step 2) |
| `validate_gold_seed.py` | Schema, enum, invariant, grounding, and coverage checks (CI-safe exit code) |
| `build_silver_ragas.py` | **Track A** — answerable silver via the RAGAS knowledge-graph generator, seeded from the frozen child chunks with matched embeddings (Step 3). Runnable machinery: needs `pip install ragas langchain-openai` + `OPENAI_API_KEY`; not run in CI. |
| `build_silver_safety.py` | **Track B** — safety / edge silver → regenerates `eval/data/silver_safety.jsonl` (adversarial / OOS / unanswerable / ambiguous / long_context) (Step 3) |
| `validate_silver.py` | Gold invariants + silver-specific gates (id namespace, dedup vs gold, Track-A leakage, OOS BM25 cross-check) for both silver files |
| `run_eval.py` | **Steps 4–7** orchestrator — runs retrieval / generation / safety / cost-latency and writes `eval/results/step*.json` + `report.md`. CI gate on hard guardrails. |
| `harness/` | Package used by `run_eval.py` (IR metrics, LLM judges, guardrail scoring, cost/latency). |

Design of record: gold seed [`eval/docs/gold_seed_design.md`](../../eval/docs/gold_seed_design.md);
silver [`eval/docs/silver_design.md`](../../eval/docs/silver_design.md);
eval pipeline [`eval/docs/eval_pipeline_checklist.md`](../../eval/docs/eval_pipeline_checklist.md).

## Running the eval pipeline (Steps 4–7)

Reuses the **real** product components (BM25 index, `GenerationPipeline`,
`InputGuard`, citation validator) and needs only an `OPENAI_API_KEY` (loaded from
the repo-root `.env`). When Qdrant + a reranker are not configured it falls back
to **BM25-only** retrieval, labeled as a lower bound.

```bash
python scripts/eval/run_eval.py --steps 4                  # offline, free (retrieval only)
python scripts/eval/run_eval.py --steps 4,5,6,7 --limit 3  # cheap paid smoke test
python scripts/eval/run_eval.py                            # full baseline → eval/results/report.md
```

Key flags: `--retriever auto|bm25|rag`, `--limit N`, `--gen-model`,
`--judge-model`, `--no-safety-generation`, `--no-gate`.

```bash
python scripts/eval/build_gold_seed.py       # regenerate the gold seed from source
python scripts/eval/validate_gold_seed.py    # validate + coverage report

python scripts/eval/build_silver_safety.py   # regenerate the safety/edge silver (Track B)
python scripts/eval/validate_silver.py       # validate both silver files present

# Track A (answerable silver) — run by the user, incurs OpenAI cost, then human-filter:
#   pip install ragas langchain-openai
#   python scripts/eval/build_silver_ragas.py --model gpt-4o
#   (human accept/edit/reject) then: python scripts/eval/validate_silver.py eval/data/silver_ragas.jsonl
```
