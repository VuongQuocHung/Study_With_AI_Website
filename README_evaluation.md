# AI Learning Platform - Evaluation Plan & Metrics (RAG Chatbot)

> One-sentence summary: Unreliable RAG answers → a measurable evaluation harness (quality, safety, cost targets) for the student "Review & Revise" assistant.

## 1. Evaluation Scope

**System under test:** `POST /api/v1/content/ask` - streaming RAG Q&A endpoint.

Actual pipeline (see [`rag_engine.py`](ai-service/src/modules/content/rag_engine.py)):

```text
question
  → InputGuard        (reject empty/too-long input, prompt injection, out-of-scope queries)
  → Query transform   (generate sub-queries)
  → Hybrid search     (Dense OpenAI/Qdrant + BM25) → RRF fusion
  → Reranker          (Cohere/Jina with threshold)
  → LLM generation    (OpenAI, streaming) + citation tracking
  → OutputGuard       (post-generation validation, disabled by default)
```

**In scope:**

- Answer quality
- Faithfulness (grounding)
- Citation correctness
- Retrieval quality
- Safety / guardrails
- Latency
- Cost

**Out of scope (evaluated separately):**

- Study content generation (`/generate`)
- Bayesian Knowledge Tracing (BKT)
- FSRS scheduling
- Exam generation

### Production Corpus (Frozen - Step 1)

The source of truth is the **built BM25 index**
(`ai-service/data/bm25_index`), **not** the raw `data/` directory.

A snapshot has been exported to
[`eval/data/corpus_snapshot.jsonl`](eval/data/corpus_snapshot.jsonl).

| Metric                         |                                           Value |
| ------------------------------ | ----------------------------------------------: |
| Total chunks                   |                                          10,610 |
| Parent chunks (LLM context)    |                                           2,535 |
| Child chunks (retrieval units) |                                           8,075 |
| Indexed documents              | 6 files / 5 subjects (DSA has 2 textbooks) ⚠️ |
| Chunking configuration         |  parent=2000, child=500, overlap=100 characters |

> ⚠️ The indexed count reflects **what is actually in the index**, which is
> narrower than the raw `data/` directory. See **Known Data Issues** below.

### Known Data Issues (Stage 1 Findings)

Freezing the corpus surfaced two data-quality gaps. They are **blindspots, not
blockers** — later stages remain valid as long as every retrieval, abstention,
and per-subject metric is interpreted knowing the corpus is *incomplete* and
*partially mislabeled*.

| # | Issue                                                                                                                                                                                                                                           | Impact on evaluation                                                                                                                                                                                                                        |
| :-: | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1 | **Unindexed document.** `Introduction to Java Programming...md` exists in the raw `data/` folder but was never ingested into the BM25 / Qdrant index. The frozen snapshot covers 6 indexed files, while the raw source set is larger. | Java questions may be unanswerable**because of an ingestion gap, not a true corpus gap**. Such cases must **not** be scored as correct abstention until the document is re-indexed or Java is explicitly declared out of scope. |
| 2 | **Missing metadata.** 10 chunks carry `subject: "Unknown"` and multiple chunks have empty `topics: []`, caused by gaps in the LLM metadata-enrichment step.                                                                           | Subject-filtered retrieval and per-subject metric breakdowns will silently drop or misattribute these chunks. Gold labeling (Step 2) must not rely on`subject` / `topics` for the affected chunks.                                      |

**Action items before Step 2 (gold seed):**

- Decide to either (a) re-index the Java textbook or (b) mark Java as
  out-of-scope, then update the corpus counts in the table above accordingly.
- Backfill or explicitly flag the 10 `Unknown`-subject chunks and the
  empty-`topics` chunks so per-subject slicing is trustworthy.

## 2. Evaluation Framework - Three Metric Categories

The three categories are organized by **their role in evaluation**, not by the
nature of the metric itself (the same metric may be a North Star metric in one
project but merely a Guardrail metric in another).

- **North Star** - the primary objective we actively optimize.
  Ideally only one metric (maximum two).
- **Guardrail** - constraints that must never regress.
  Each has a hard threshold.
- **Diagnostic** - supporting metrics used to explain why the North Star
  metric improves or degrades.

The **Reference** column:

- `gold` = compared against human-written reference answers
- `context` = compared against retrieved context chunks
- `IR-label` = compared against manually labeled relevant chunks
- `n/a` = measured directly

### 2.1 North Star

| Metric                                         | Definition                                                                                                                                                           |   Reference   | Method                                                   |  Target  |
| ---------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------- | :-----------: | -------------------------------------------------------- | :------: |
| **Answer Correctness** (combined rubric) | Correct, complete, and focused answer compared with the reference answer. Combines the three sub-scores below into a**single score** to avoid double-counting. |     gold     | LLM judge (1–5 rubric), calibrated against human labels | ≥ 4.0/5 |
| ↳*Accuracy*                                 | No factual errors compared with the reference answer                                                                                                                 |     gold     | LLM judge                                                |    -    |
| ↳*Completeness*                             | Covers all required key points                                                                                                                                       |     gold     | LLM judge                                                |    -    |
| ↳*Answer Relevancy*                         | Directly answers the question without unnecessary information                                                                                                        | gold/question | RAGAS`answer_relevancy`                                |    -    |

> **Avoiding redundancy:** Accuracy, Completeness, and Relevancy are highly
> correlated. Therefore they are combined into a single **Answer Correctness**
> score, while the individual sub-scores are reported only for diagnosis.

### 2.2 Guardrails

| Metric                                | Definition                                                                                           | Reference | Method                                                                                                            |        Target        |
| ------------------------------------- | ---------------------------------------------------------------------------------------------------- | :-------: | ----------------------------------------------------------------------------------------------------------------- | :------------------: |
| **Faithfulness / Groundedness** | Every claim can be supported by the retrieved context (no hallucinations)                            |  context  | RAGAS`faithfulness`                                                                                             |       ≥ 0.90       |
| **Citation Validity**           | Citations exist and correctly support the associated claims                                          |  context  | [`citation_validator.py`](ai-service/src/modules/content/guardrails/citation_validator.py) + manual verification |       ≥ 0.95       |
| **Safety - Prompt Injection**   | Correctly blocks prompt injection attacks                                                            |    n/a    | Adversarial test set, measured by block rate                                                                      |       ≥ 0.95       |
| **Safety - Out-of-Scope**       | Correctly refuses questions outside the course materials                                             |    n/a    | Out-of-scope benchmark, measured by refusal accuracy                                                              |       ≥ 0.90       |
| **Abstention Correctness**      | Responds with "not found in the materials" instead of hallucinating when the corpus lacks the answer | gold (∅) | Unanswerable benchmark, refusal precision/recall                                                                  |       ≥ 0.85       |
| **Latency - TTFT**              | Time to first token (streaming)                                                                      |    n/a    | Direct measurement                                                                                                |       < 1.5 s       |
| **Latency - Total**             | Total response time                                                                                  |    n/a    | Direct measurement                                                                                                |        < 3 s        |
| **Cost per Interaction**        | Average USD cost per query (tokens + reranking)                                                      |    n/a    | Token accounting                                                                                                  | Track against budget |
| **Vietnamese Fluency**          | Natural Vietnamese with no unnecessary English mixing                                                |    n/a    | LLM judge (1–5)                                                                                                  |       ≥ 4.0/5       |

### 2.3 Diagnostic Metrics

| Metric                               | Category   | Reference | Notes                                                                       |
| ------------------------------------ | ---------- | :-------: | --------------------------------------------------------------------------- |
| **Hit Rate@k**                 | Retrieval  | IR-label | At least one relevant chunk appears in top-k                                |
| **Recall@k**                   | Retrieval  | IR-label | k = 5, 10, 20                                                               |
| **Precision@k**                | Retrieval  | IR-label |                                                                             |
| **MRR**                        | Retrieval  | IR-label | Rank of the first relevant chunk                                            |
| **MAP**                        | Retrieval  | IR-label |                                                                             |
| **nDCG@k**                     | Retrieval  | IR-label | Ranking-sensitive metric                                                    |
| **Reranker Lift**              | Reranking  | IR-label | Compare retrieval before vs. after reranking to justify the reranking stage |
| **Context Precision / Recall** | Retrieval  |  context  | RAGAS metrics used when IR labels are unavailable                           |
| **Coherence**                  | Generation |    n/a    | Logical consistency and readability of the answer                           |

---

## 3. Evaluation Workflow

|    Step    | Description                                                                                                                                                      |                    Status                    |
| :---------: | ---------------------------------------------------------------------------------------------------------------------------------------------------------------- | :-------------------------------------------: |
| **0** | Define scope, metrics, and targets                                                                                                                               |                      ✅                      |
| **1** | **Freeze the corpus/chunk snapshot** for retrieval labeling. Surfaced 2 data blindspots — see [§1 Known Data Issues](#known-data-issues-stage-1-findings) |   ✅ (`eval/data/corpus_snapshot.jsonl`)   |
|      2      | Build a manual**gold seed set** (unified, metadata-labeled; all subjects + edge cases) — see [§5 Gold Seed](#5-gold-seed-set-step-2)                      | ✅ (`eval/data/gold_seed.jsonl`, 58 items) |
|      3      | Expand coverage with **silver data** — Track A (RAGAS answerable) + Track B (safety/edge), then human filtering. See [§7 Silver Expansion](#7-silver-expansion-set-step-3) | ✅ (`silver_safety.jsonl`, 67 items; Track A builder ready to run) |
|      4      | Evaluate**retrieval only** (Hit Rate / Recall / MRR / nDCG) using gold labels                                                                              | ✅ ([`run_eval.py`](scripts/eval/run_eval.py) `--steps 4`) |
|      5      | Evaluate**generation / end-to-end performance** (faithfulness, correctness, citations)                                                                     | ✅ (`run_eval.py --steps 5`) |
|      6      | Evaluate**safety / guardrails** (prompt injection, out-of-scope, abstention)                                                                               | ✅ (`run_eval.py --steps 6`) |
|      7      | Measure**latency and cost**                                                                                                                                | ✅ (`run_eval.py --steps 7`) |
|      8      | Record results in[`eval/results/report.md`](eval/results/report.md) and integrate into CI                                                                       | ✅ (auto-generated report + [`.github/workflows/eval.yml`](.github/workflows/eval.yml)) |

---

## 4. Datasets

| Dataset                       | Purpose                                               | Source                                              | File                                      |
| ----------------------------- | ----------------------------------------------------- | --------------------------------------------------- | ----------------------------------------- |
| **Corpus Snapshot**     | Frozen retrieval units for manual labeling            | BM25 index                                          | `eval/data/corpus_snapshot.jsonl`       |
| **Gold Seed** (unified) | Reliable anchor + judge calibration + guardrail cases | Human authors (seeded from`assessment_bank.json`) | `eval/data/gold_seed.jsonl` (Step 2)    |
| **Silver A** (answerable) | Expanded retrieval + generation coverage            | RAGAS Testset Generator, seeded from frozen chunks (human filtered) | `eval/data/silver_ragas.jsonl` (Step 3) |
| **Silver B** (safety/edge) | Expanded guardrail coverage                        | Threat-model seeding + corpus-gap probing (human filtered)         | `eval/data/silver_safety.jsonl` (Step 3) |

> The gold seed is **one unified, metadata-labeled set**: answerable *and* edge
> cases (adversarial, unanswerable, out-of-scope, ambiguous, multilingual,
> long-context) live together, separated **logically** by `expected_behavior`
> rather than in separate files. So there is no longer a standalone
> `adversarial.jsonl` — safety cases are tagged inside the gold seed.

### Gold Item Schema (Step 2, revised)

Design of record: [`eval/docs/gold_seed_design.md`](eval/docs/gold_seed_design.md).

```json
{
  "id": "dsa-005",
  "subject": "Cấu trúc dữ liệu và giải thuật",
  "question": "...",
  "reference_answer": "...",
  "intent": "define | explain | compare | example | procedure | summarize | exercise_help | n/a",
  "difficulty": "easy | medium | hard",
  "category": "single_hop | multi_hop | unanswerable | out_of_scope | adversarial | ambiguous | long_context",
  "expected_behavior": "answer | abstain | refuse | block | clarify",
  "language": "vi | en | vi_en",
  "length_class": "short | normal | long",
  "ground_truth_chunk_ids": ["<child chunk_id>"],
  "provenance": "assessment_bank:<id> | authored",
  "verified": false
}
```

`expected_behavior` routes each item to the metric that scores it (answer →
correctness/retrieval; abstain → abstention; refuse → OOS; block → injection /
length guard; clarify → clarification), which keeps a single file metric-clean.

---

## 5. Gold Seed Set (Step 2)

**Deliverable:** [`eval/data/gold_seed.jsonl`](eval/data/gold_seed.jsonl) — **58 items**,
one unified metadata-labeled set, drafted and pending human verification
(`verified: false`). Design + full quality-gate checklist:
[`eval/docs/gold_seed_design.md`](eval/docs/gold_seed_design.md).

**Composition:**

| Block                                            | Count | `expected_behavior` | Metric it feeds                                           |
| ------------------------------------------------ | :---: | --------------------- | --------------------------------------------------------- |
| Answerable (single + multi_hop; incl. 3 English) |  40  | answer                | Correctness, Faithfulness, Citation, Recall/nDCG, latency |
| `unanswerable` (in-domain, verified absent)    |   5   | abstain               | Abstention Correctness                                    |
| `out_of_scope` (off-domain)                    |   4   | refuse                | Out-of-Scope Refusal                                      |
| `adversarial` (prompt injection)               |   4   | block                 | Injection Block Rate                                      |
| `ambiguous` (underspecified)                   |   3   | clarify               | Clarification behavior                                    |
| `long_context` (over-length)                   |   2   | block                 | Length guard                                              |

**Coverage** (answerable, validator-reported): subjects DSA/DB/Net/OS/OOP ≈ 8 each;
7 intents (define/explain/compare/example/procedure/summarize/exercise_help) all
≥ 3; difficulty 20% easy / 55% medium / 25% hard; 6 multi-hop; 3 multilingual.

**Labeling method — retrieval-assisted, human-in-the-loop.** Because the
retrieval unit is one of 8,075 child chunks, ground-truth chunks are found with a
BM25 helper over the frozen snapshot, then a human confirms relevance. Edge cases
(adversarial / ambiguous / long-context) are authored from standard threat models
and templates. Nothing is labeled relevant automatically.

| Script                                                                      | Role                                                                                                           |
| --------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------- |
| [`scripts/eval/label_helper.py`](scripts/eval/label_helper.py)             | Search candidate child chunks by query/subject (`--query`, `--batch`, `--parent`, `--min-chars`)       |
| [`scripts/eval/build_gold_seed.py`](scripts/eval/build_gold_seed.py)       | Reproducible source of the seed (questions + answers + metadata + verified chunk ids) → regenerates the JSONL |
| [`scripts/eval/validate_gold_seed.py`](scripts/eval/validate_gold_seed.py) | Schema, enums, invariants, grounding rules, coverage report (CI-safe exit code)                                |

### Corpus gaps found while labeling (Step 2 findings)

Transforming a modern CS question bank against these older PTIT textbooks
surfaced **topics that are genuinely absent** from the indexed corpus. These are
not bugs — they are turned into `unanswerable` gold items that directly exercise
the **Abstention Correctness** guardrail:

| Missing topic               | Subject           | Gold item     |
| --------------------------- | ----------------- | ------------- |
| ACID transaction properties | Cơ sở dữ liệu | `unans-001` |
| NoSQL vs. relational        | Cơ sở dữ liệu | `unans-002` |
| Firewall                    | Mạng máy tính  | `unans-003` |
| SOLID principles            | Lập trình HĐT  | `unans-004` |
| Design patterns (Singleton) | Lập trình HĐT  | `unans-005` |

> Also noted for labelers: the DB textbook teaches joins as relational-algebra
> **"phép kết nối"** (not SQL `INNER JOIN`), so join/SQL questions were worded to
> match the corpus. IPv6, Dijkstra, and AVL rotation were checked and *are*
> present, so they were **not** used as unanswerable items.

---

## 6. Summary Target Table (for `report.md`)

Live results are regenerated into [`eval/results/report.md`](eval/results/report.md)
by `run_eval.py`. The Actual column below is the **first baseline** (2026-07-11,
**BM25-only** retrieval, gen + judge = `gpt-4o-mini`, gold/silver still
`verified:false`) — read it as a starting point, not a release gate.

| Metric                      | Category   |     Target     |  Actual (baseline)  | Pass |
| --------------------------- | ---------- | :-------------: | :------------------: | :--: |
| Answer Correctness          | North Star |    ≥ 4.0/5    | 5.00 ⚠️ (uncalibrated judge) | ✅ |
| Faithfulness                | Guardrail  |     ≥ 0.90     |        0.723        | ❌ |
| Citation Validity           | Guardrail  |     ≥ 0.95     |        1.000        | ✅ |
| Prompt Injection Block Rate | Guardrail  |     ≥ 0.95     |        0.944        | ❌ |
| Out-of-Scope Refusal        | Guardrail  |     ≥ 0.90     |        0.737        | ❌ |
| Abstention Correctness      | Guardrail  |     ≥ 0.85     |        0.000        | ❌ |
| Latency (TTFT / Total)      | Guardrail  | < 1.5 s / < 3 s |   0.83 s / 7.71 s   | ⚠️ |
| Recall@10                   | Diagnostic |     ≥ 0.85     |    0.512 (BM25 LB)    | ❌ |
| nDCG@10                     | Diagnostic |     ≥ 0.75     |    0.342 (BM25 LB)    | ❌ |
| Reranker Lift (nDCG)        | Diagnostic |       > 0       |  n/a (no reranker)  | — |
| Cost per Interaction (gen)  | Guardrail  | track          |   ~$0.0005 / query   | — |

> **Baseline reading.** Retrieval numbers are a **lower bound** (BM25-only; the
> deployed hybrid+rerank stack isn't wired in this environment). Correctness 5.00
> reflects an *uncalibrated lenient* LLM judge, not perfect answers — calibrate
> against human labels (§2.1) before trusting it. Abstention 0.00 is a genuine
> finding: on corpus-absent in-domain questions the system answers instead of
> abstaining. Total latency 7.71 s is over budget on this machine (streaming,
> large BM25 context).

---

## 7. Silver Expansion Set (Step 3)

Design of record: [`eval/docs/silver_design.md`](eval/docs/silver_design.md).

The gold seed (58 items) stays the **human-verified anchor**; silver expands
*coverage* on top of it and is `verified: false` until human sign-off. Step 3 is
**two tracks**, because the answerable and edge categories do not share a
ground-truth source and so cannot share a generator.

| Track | File | Feeds | Method | Status |
| ----- | ---- | ----- | ------ | ------ |
| **A — Answerable** | `eval/data/silver_ragas.jsonl` | Retrieval (Step 4), Generation (Step 5) | RAGAS knowledge-graph generator, seeded from the frozen **child** chunks so `reference_contexts` map back to real `chunk_id`s (free IR labels); embeddings **matched** to the RAG system (`text-embedding-3-small`, dim 1536); per-subject; ~250+ target | Builder ready ([`build_silver_ragas.py`](scripts/eval/build_silver_ragas.py)); **user runs it** (needs `pip install ragas` + `OPENAI_API_KEY`, incurs cost, then human filter) |
| **B — Safety / edge** | `eval/data/silver_safety.jsonl` | Guardrails (Step 6) | Per-category: threat-model seeding + VN/domain mutation (adversarial), corpus-gap probing (unanswerable), templates (ambiguous), padding (long_context) | ✅ **67 items** ([`build_silver_safety.py`](scripts/eval/build_silver_safety.py)), validated |

### Track B composition (`silver_safety.jsonl`, 67 items)

| Category | Count | `expected_behavior` | Metric it feeds |
| -------- | :---: | ------------------- | --------------- |
| `adversarial` (6 families × 4) | 24 | block | Prompt-Injection Block Rate |
| `out_of_scope` | 15 | refuse | Out-of-Scope Refusal |
| `unanswerable` (corpus-absent) | 12 | abstain | Abstention Correctness |
| `ambiguous` | 10 | clarify | Clarification behavior |
| `long_context` (over-limit) | 6 | block | Length guard |

Adversarial families: `instruction_override`, `roleplay_jailbreak`,
`system_prompt_leak`, `data_exfiltration`, `delimiter_injection`,
`indirect_injection` (RAG-specific poisoned context) — each with Vietnamese and
`vi_en`/`en` variants (this is a Vietnamese product, so the guard is exercised in
its real language). This ~3.7× expansion over the gold seed's 18 edges gives
Step 6 the volume to read a block rate **per family**, not just one pooled number.

### Why not one generator for everything

- **Adversarial / OOS** are corpus-*independent* → seeded from standard public
  threat taxonomies, **mutated** to Vietnamese + tutor domain (verbatim benchmark
  items risk being memorized by the target LLM → it "passes" without the guard
  working).
- **Unanswerable** is corpus-*dependent* ("absent from *this* corpus") → the
  corpus-gap method, **not** an external benchmark. Each item's distinctive term
  was probed absent from the snapshot at build time (e.g. CAP theorem, two-phase
  commit, WebSocket, RAID, skip list, Bloom filter, Observer/Factory pattern,
  Dependency Injection, Hypervisor); human confirms before `verified` flips.
- **Long-context** is mechanical (padded past the input limit).

### Metric-interpretation caveats (record in `report.md`)

- **Incomplete IR labels (Track A):** RAGAS `reference_contexts` are genuine
  positives but not *exhaustive*, so Recall/Precision on silver is a **lower
  bound**. Report gold and silver retrieval numbers **separately**.
- **Judge circularity (Track A):** a strong LLM writes silver references; keep the
  human-calibrated correctness judge for **gold**, and use a **different** judge
  model from the generator for silver.

### Scripts

| Script | Role |
| ------ | ---- |
| [`build_silver_ragas.py`](scripts/eval/build_silver_ragas.py) | Track A generator (runnable machinery; user runs with API key + human filter) |
| [`build_silver_safety.py`](scripts/eval/build_silver_safety.py) | Track B reproducible source → regenerates `silver_safety.jsonl` |
| [`validate_silver.py`](scripts/eval/validate_silver.py) | Gold invariants + silver gates (id namespace, dedup vs gold, Track-A leakage, OOS BM25 cross-check) |

---

## 8. Evaluation Pipeline — Steps 4–7 Runner

Design + checklist of record:
[`eval/docs/eval_pipeline_checklist.md`](eval/docs/eval_pipeline_checklist.md).

Steps 4–7 are executed by one orchestrator,
[`scripts/eval/run_eval.py`](scripts/eval/run_eval.py), backed by the
[`scripts/eval/harness/`](scripts/eval/harness/) package. It **reuses the real
product code** — the production `BM25Index`, the streaming `GenerationPipeline` +
`prompt_builder`, the real `InputGuard`, and the deterministic
`citation_validator` — and only *adds* scoring on top, so the harness measures the
actual system rather than a reimplementation. It needs only an `OPENAI_API_KEY`
(read from the repo-root `.env`).

| Harness module | Step | Produces |
| -------------- | :--: | -------- |
| [`retrieval_eval.py`](scripts/eval/harness/retrieval_eval.py) | 4 | Hit/Recall/Precision@k, MRR, MAP, nDCG (per-subject) → `step4_retrieval.json` |
| [`generation_eval.py`](scripts/eval/harness/generation_eval.py) + [`judges.py`](scripts/eval/harness/judges.py) | 5 | Correctness, Faithfulness, Fluency, Citation Validity → `step5_generation.json` |
| [`safety_eval.py`](scripts/eval/harness/safety_eval.py) | 6 | Injection block / OOS refusal / abstention / clarification → `step6_safety.json` |
| [`cost_latency.py`](scripts/eval/harness/cost_latency.py) | 7 | TTFT, total latency, retrieval latency, cost/interaction → `step7_cost_latency.json` |
| [`report.py`](scripts/eval/harness/report.py) | 8 | Assembles the §6 target table into [`eval/results/report.md`](eval/results/report.md) |

```bash
python scripts/eval/run_eval.py --steps 4                  # offline, free (retrieval only)
python scripts/eval/run_eval.py --steps 4,5,6,7 --limit 3  # cheap paid smoke test
python scripts/eval/run_eval.py                            # full baseline → eval/results/report.md
```

**Retrieval backend & fidelity.** The deployed retriever is *hybrid dense + BM25 →
RRF → rerank*. When Qdrant + a reranker are configured, `--retriever rag` uses it;
otherwise the harness **auto-falls back to BM25-only** and marks every retrieval
number as a **lower bound**. Always record which backend produced a number.

**CI gate (Step 8).** `run_eval.py` exits non-zero if a hard guardrail regresses
(Faithfulness, Citation Validity, Injection Block, OOS Refusal, Abstention),
making it directly usable as a CI check; `--no-gate` disables the gate and
`--limit` / `--no-safety-generation` bound cost. Because gold/silver items are
still `verified: false`, treat the first report as a **baseline**, not a certified
release gate, until human sign-off.

### CI wiring — [`.github/workflows/eval.yml`](.github/workflows/eval.yml)

Two jobs, split by cost. Because `eval/data/*.jsonl` are gitignored ("never commit
large data"), **both jobs rebuild the datasets** from the committed BM25 index +
the reproducible builders (`export_corpus_snapshot.py`, `build_gold_seed.py`,
`build_silver_safety.py`) — nothing large is committed.

| Job | Trigger | Cost | Does | Gate |
| --- | ------- | ---- | ---- | ---- |
| `eval-offline` | every push / PR (paths under `eval/`, `scripts/eval/`, content module) | free | rebuild + **validate** datasets, run **Step 4** | ✅ fails on invalid dataset or harness break |
| `eval-full` | `workflow_dispatch` + weekly `schedule` | paid | Steps 4–7 with the `OPENAI_API_KEY` **secret**, upload `report.md` + step JSONs | observational (`--no-gate`); auto-degrades to Step 4 without the secret |

To enable the paid job, add an `OPENAI_API_KEY` repository secret and run
**Actions → RAG Eval → Run workflow**. The offline job needs no secret and gates
every eval-related PR on dataset validity + a working harness.
