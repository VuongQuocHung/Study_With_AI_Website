# scripts/eval — RAG evaluation scripts

Scripts for the evaluation harness. They operate on data under `../../eval/`
(repo-relative paths are resolved automatically, so run them from anywhere).

| Script | Purpose |
|--------|---------|
| `export_corpus_snapshot.py` | Freeze the built BM25 index → `eval/data/corpus_snapshot.jsonl` (Step 1) |
| `label_helper.py` | Retrieval-assisted labeling: BM25 search over the snapshot to find candidate child chunks (`--query`, `--subject`, `--batch`, `--parent`, `--min-chars`) |
| `build_gold_seed.py` | Reproducible source of the unified gold seed → regenerates `eval/data/gold_seed.jsonl` |
| `validate_gold_seed.py` | Schema, enum, invariant, grounding, and coverage checks (CI-safe exit code) |

Design of record for the gold seed: [`eval/docs/gold_seed_design.md`](../../eval/docs/gold_seed_design.md).

```bash
python scripts/eval/build_gold_seed.py       # regenerate the seed from source
python scripts/eval/validate_gold_seed.py    # validate + coverage report
```
