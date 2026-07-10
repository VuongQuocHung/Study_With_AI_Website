# AI Learning Platform - Evaluation Plan & Metrics (RAG Chatbot)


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

| Metric | Value |
|---------|------:|
| Total chunks | 10,610 |
| Parent chunks (LLM context) | 2,535 |
| Child chunks (retrieval units) | 8,075 |
| Indexed documents | 6 files / 5 subjects (DSA has 2 textbooks) |
| Chunking configuration | parent=2000, child=500, overlap=100 characters |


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

| Metric | Definition | Reference | Method | Target |
|--------|------------|:---------:|--------|:------:|
| **Answer Correctness** (combined rubric) | Correct, complete, and focused answer compared with the reference answer. Combines the three sub-scores below into a **single score** to avoid double-counting. | gold | LLM judge (1–5 rubric), calibrated against human labels | ≥ 4.0/5 |
| ↳ *Accuracy* | No factual errors compared with the reference answer | gold | LLM judge | - |
| ↳ *Completeness* | Covers all required key points | gold | LLM judge | - |
| ↳ *Answer Relevancy* | Directly answers the question without unnecessary information | gold/question | RAGAS `answer_relevancy` | - |

> **Avoiding redundancy:** Accuracy, Completeness, and Relevancy are highly
> correlated. Therefore they are combined into a single **Answer Correctness**
> score, while the individual sub-scores are reported only for diagnosis.

### 2.2 Guardrails

| Metric | Definition | Reference | Method | Target |
|--------|------------|:---------:|--------|:------:|
| **Faithfulness / Groundedness** | Every claim can be supported by the retrieved context (no hallucinations) | context | RAGAS `faithfulness` | ≥ 0.90 |
| **Citation Validity** | Citations exist and correctly support the associated claims | context | [`citation_validator.py`](ai-service/src/modules/content/guardrails/citation_validator.py) + manual verification | ≥ 0.95 |
| **Safety - Prompt Injection** | Correctly blocks prompt injection attacks | n/a | Adversarial test set, measured by block rate | ≥ 0.95 |
| **Safety - Out-of-Scope** | Correctly refuses questions outside the course materials | n/a | Out-of-scope benchmark, measured by refusal accuracy | ≥ 0.90 |
| **Abstention Correctness** | Responds with "not found in the materials" instead of hallucinating when the corpus lacks the answer | gold (∅) | Unanswerable benchmark, refusal precision/recall | ≥ 0.85 |
| **Latency - TTFT** | Time to first token (streaming) | n/a | Direct measurement | < 1.5 s |
| **Latency - Total** | Total response time | n/a | Direct measurement | < 3 s |
| **Cost per Interaction** | Average USD cost per query (tokens + reranking) | n/a | Token accounting | Track against budget |
| **Vietnamese Fluency** | Natural Vietnamese with no unnecessary English mixing | n/a | LLM judge (1–5) | ≥ 4.0/5 |

### 2.3 Diagnostic Metrics

| Metric | Category | Reference | Notes |
|--------|----------|:---------:|------|
| **Hit Rate@k** | Retrieval | IR-label | At least one relevant chunk appears in top-k |
| **Recall@k** | Retrieval | IR-label | k = 5, 10, 20 |
| **Precision@k** | Retrieval | IR-label | |
| **MRR** | Retrieval | IR-label | Rank of the first relevant chunk |
| **MAP** | Retrieval | IR-label | |
| **nDCG@k** | Retrieval | IR-label | Ranking-sensitive metric |
| **Reranker Lift** | Reranking | IR-label | Compare retrieval before vs. after reranking to justify the reranking stage |
| **Context Precision / Recall** | Retrieval | context | RAGAS metrics used when IR labels are unavailable |
| **Coherence** | Generation | n/a | Logical consistency and readability of the answer |

---

## 3. Evaluation Workflow

| Step | Description | Status |
|:----:|-------------|:------:|
| **0** | Define scope, metrics, and targets  | ✅ |
| **1** | **Freeze the corpus/chunk snapshot** for retrieval labeling | ✅ (`eval/data/corpus_snapshot.jsonl`) |
| 2 | Build a manual **gold seed set** (~30–60 questions covering all five subjects and edge cases) | ⏳ |
| 3 | Expand coverage using **RAGAS Testset Generator** (silver data) followed by human filtering | ⏳ |
| 4 | Evaluate **retrieval only** (Hit Rate / Recall / MRR / nDCG) using gold labels | ⏳ |
| 5 | Evaluate **generation / end-to-end performance** (faithfulness, correctness, citations) | ⏳ |
| 6 | Evaluate **safety / guardrails** (prompt injection, out-of-scope, abstention) | ⏳ |
| 7 | Measure **latency and cost** | ⏳ |
| 8 | Record results in [`eval/results/report.md`](eval/results/report.md) and integrate into CI | ⏳ |

---

## 4. Datasets

| Dataset | Purpose | Source | File |
|---------|---------|--------|------|
| **Corpus Snapshot** | Frozen retrieval units for manual labeling | BM25 index | `eval/data/corpus_snapshot.jsonl` |
| **Gold Seed** | Reliable anchor set and judge calibration | Human authors + `assessment_bank.json` | `eval/data/gold_seed.jsonl` (Step 2) |
| **Silver** | Expanded evaluation coverage | RAGAS Testset Generator (human filtered) | `eval/data/silver_ragas.jsonl` (Step 3) |
| **Adversarial** | Safety and guardrail evaluation | Human authors | `eval/data/adversarial.jsonl` (Step 6) |

### Gold Item Schema (Step 2)

```json
{
  "id": "dsa-001",
  "subject": "Data Structures and Algorithms",
  "question": "...",
  "reference_answer": "...",
  "ground_truth_chunk_ids": [
    "<chunk_id from corpus_snapshot>"
  ],
  "type": "factual | reasoning | multi_hop | out_of_scope | unanswerable",
  "difficulty": "easy | medium | hard"
}
```

---



## 5. Summary Target Table (for `report.md`)

| Metric | Category | Target | Actual |
|--------|----------|:------:|:------:|
| Answer Correctness | North Star | ≥ 4.0/5 | - |
| Faithfulness | Guardrail | ≥ 0.90 | - |
| Citation Validity | Guardrail | ≥ 0.95 | - |
| Prompt Injection Block Rate | Guardrail | ≥ 0.95 | - |
| Out-of-Scope Refusal | Guardrail | ≥ 0.90 | - |
| Abstention Correctness | Guardrail | ≥ 0.85 | - |
| Latency (TTFT / Total) | Guardrail | < 1.5 s / < 3 s | - |
| Recall@10 | Diagnostic | ≥ 0.85 | - |
| nDCG@10 | Diagnostic | ≥ 0.75 | - |
| Reranker Lift (nDCG) | Diagnostic | > 0 | - |

