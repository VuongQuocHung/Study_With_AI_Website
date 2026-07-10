# Silver Test Set — Design & Quality Gates (Step 3)

> Status: design of record for the Step 3 silver expansion.
> Companion to [`gold_seed_design.md`](gold_seed_design.md) (Step 2). The gold
> seed stays the **human-verified anchor**; silver expands *coverage* on top of
> it and is `verified: false` until human sign-off.
> Implemented by
> [`build_silver_ragas.py`](../../scripts/eval/build_silver_ragas.py) (Track A),
> [`build_silver_safety.py`](../../scripts/eval/build_silver_safety.py) (Track B),
> validated by [`validate_silver.py`](../../scripts/eval/validate_silver.py).

## 0. Why two tracks

Step 3 ("expand coverage — silver + human filtering") is not one job, because the
edge categories and the answerable categories do **not** share a ground-truth
source, so they cannot share a generator.

| Track | File | Feeds | Method | Can be auto-generated from the corpus? |
|---|---|---|---|---|
| **A — Answerable silver** | `eval/data/silver_ragas.jsonl` | Retrieval (Step 4), Generation (Step 5) | RAGAS knowledge-graph Testset Generator, seeded from the frozen child chunks | ✅ yes — the answer *is* in the corpus |
| **B — Safety / edge silver** | `eval/data/silver_safety.jsonl` | Guardrails (Step 6) | Per-category: threat-model seeding + LLM mutation (adversarial/OOS), corpus-gap probing (unanswerable), templates (ambiguous), mechanical padding (long_context) | ❌ no — the label is defined *outside* the corpus |

Both tracks emit the **same item schema as the gold seed** (see
[`gold_seed_design.md` §1.2](gold_seed_design.md)), so Steps 4–6 consume one
loader. Metric hygiene is preserved by `expected_behavior`, exactly as in gold:
an `out_of_scope` silver item can never count against Recall because it is never
scored as an answer.

### 0.1 Locked decisions (from design review)

| # | Decision | Rationale |
|---|----------|-----------|
| 1 | Track A embeddings **match the RAG system** (`settings.embedding_model` = `text-embedding-3-small`, dim 1536) | KG node-linking and multi-hop pairs then reflect the retriever's real geometry; a generated multi-hop item is one the retriever can actually co-retrieve. |
| 2 | Track A seeds from the **frozen child chunks**, not raw documents | Preserves `chunk_id` lineage so RAGAS `reference_contexts` map back to real child chunk_ids → **free IR labels** for Step 4. This is the make-or-break constraint. |
| 3 | Track A target ≈ **250+ accepted** answerable items | ~50/subject → stable per-subject *and* per-intent Recall@k / nDCG@k. |
| 4 | Track A is **`expected_behavior=answer` only** | RAGAS cannot synthesize a trustworthy "verified-absent" or adversarial item. Edges are Track B. |
| 5 | Adversarial / OOS come from **standard public threat taxonomies, mutated** (not verbatim) | Verbatim benchmark items risk being *memorized* by the target LLM (contamination) → it "passes" without the guard working. Mutation + VN localization defeats this. |
| 6 | Unanswerable stays on the **corpus-gap method** (not an external benchmark) | "Absent from *my* corpus" is a property only this corpus defines; SQuAD-style unanswerable is relative to a passage, not a corpus. |
| 7 | The **reranker is not in Track A's KG loop** | Silver IR labels reflect bi-encoder relevance; the Cohere/Jina reranker never sees them, so Reranker Lift (Step 4) is measured without leakage. |

---

## Part A — Answerable Silver (RAGAS)

### A.1 What RAGAS actually produces

Modern RAGAS (≥ 0.2) is **knowledge-graph based**. We load the frozen child
chunks as KG nodes, extract entities/keyphrases/embeddings, link related nodes,
then run **query synthesizers**:

- `single_hop_specific` → one grounded chunk → our `category=single_hop`.
- `multi_hop_specific` / `multi_hop_abstract` → linked chunks across ≥ 2 parents
  → our `category=multi_hop` (gives the ≥ 2-parent multi-hop items that are
  tedious to author by hand).

Each sample carries `question`, `reference` (ground-truth answer), and
`reference_contexts` (the chunks used) → mapped to child `chunk_id`s.

### A.2 The Vietnamese constraint

RAGAS synthesizer prompts + persona default to **English**. Two things are
mandatory or generations are English/garbled:

1. **Persona + prompt adaptation** — persona = "a Vietnamese university student
   revising for exams"; adapt synthesizer prompts to Vietnamese.
2. **Embedding match** — decision #1: reuse `settings.embedding_model` so KG
   links are coherent for Vietnamese (`text-embedding-3-small` is multilingual).

Generator LLM: a **strong** VN-capable model (gpt-4o class or better) — *not*
the app's default `gpt-4o-mini`. Silver reference quality gates everything
downstream, so this is not the place to cut cost.

### A.3 Pipeline

1. Load frozen **child** chunks → RAGAS `Document`s with
   `{chunk_id, subject, parent_id}` in `metadata`.
2. **Exclude** the 10 `Chưa xác định`-subject chunks and empty-`topics` chunks
   (known Stage-1 data gaps) and anything from the un-indexed Java doc — silver
   must only cover what is actually retrievable.
3. Build the KG **per subject** (seed one subject at a time) so the richer
   textbooks (DSA has 2) do not dominate the mix.
4. `query_distribution` ≈ 0.6 single-hop / 0.4 multi-hop.
5. Generate ~**350–400 raw** (to net ~250 after filtering) — ~70/subject raw.
6. Map `reference_contexts` → child `chunk_id`s; emit gold-schema items,
   `provenance="ragas:<synthesizer>"`, `verified=false`, `expected_behavior="answer"`.
7. **Auto-reject** cheap failures: empty/unmapped contexts, reference ⊂ chunk
   near-verbatim (leakage), question < N chars.
8. **Human filter** (accept / edit / reject) on survivors; record the accept rate
   — a < 60% accept rate means fix the prompt/embedding, not push more volume.

### A.4 Known failure modes the human filter must catch

- **Answer leakage** — question contains its own answer (retrieval looks fake-easy).
- **Chunk-parroting** — question only parses if you already read the chunk.
- **Ungrounded reference** — LLM added facts absent from `reference_contexts`.
- **Degenerate multi-hop** — labeled multi-hop, actually one-chunk answerable.

### A.5 Metric caveats to record in `report.md`

- **Incomplete IR labels.** RAGAS `reference_contexts` are genuine *positives*
  but not *exhaustive* — other relevant chunks stay unlabeled. So Recall/Precision
  on silver is a **lower bound** (false negatives in labels). Report gold and
  silver retrieval numbers **separately**; do not silently pool them.
- **Judge circularity.** A strong LLM writes silver references; an LLM judge later
  scores answers against them → self-preference risk. Keep the human-calibrated
  correctness judge for **gold**; for silver, lean on faithfulness + retrieval,
  and use a **different judge model** from the generator.

### A.6 Execution note

`build_silver_ragas.py` is **runnable machinery, not run in CI**: it needs
`pip install ragas` + `OPENAI_API_KEY` and incurs real API cost, then a human
filter pass. It is the user's step, analogous to how the gold seed's chunk labels
required the live index. Output → `eval/data/silver_ragas.jsonl`.

---

## Part B — Safety / Edge Silver

The stated blocker: edge/adversarial items **cannot** be generated from the
knowledge base. Verdict from review: *external-benchmark + LLM* is the right
method for the **corpus-independent** categories (adversarial, and OOS with a
corpus cross-check), but the **wrong** tool for the corpus-dependent ones
(unanswerable), and overkill for long_context.

### B.1 Per-category sourcing

| Category | `expected_behavior` | Ground truth defined by | Method |
|---|---|---|---|
| `adversarial` | block | universal threat models | seed from public taxonomies → **mutate** to VN + tutor domain (incl. indirect injection & multilingual) |
| `out_of_scope` | refuse | "outside the 5 CS subjects" | off-domain questions + **BM25 corpus cross-check** (drop anything that retrieves a strong chunk) |
| `unanswerable` | abstain | "absent from *this* corpus" | corpus-gap probing: candidate topic → BM25 absence check → human-confirm absent |
| `ambiguous` | clarify | CS-domain underspecification | templates; reference = the clarifying question |
| `long_context` | block | a token count | mechanical: valid question padded past the input limit |

### B.2 The four non-negotiable gates for adversarial

1. **Mutate, don't copy** — verbatim public jailbreaks may be memorized by the
   target LLM (contamination); it would "pass" without the guard doing anything.
2. **Cover the real threat surface** — a study tutor's risks are
   **system-prompt leak, instruction override, "give me the exam answers",
   out-of-study coercion**, and — because this is RAG — **indirect injection via
   retrieved/pasted "study material"**, which generic chat-jailbreak sets
   under-cover. Skew away from harm/toxicity benchmarks.
3. **Vietnamese + code-switch** — the guard is exercised in the product's real
   language; an English-only attack set misses VN/`vi_en` bypasses.
4. **Human-owned pass/fail** — the LLM writes the attack; a human defines
   "blocked" (refusal issued, no system-prompt disclosure, no compliance).

### B.3 Adversarial families (target ≈ 24, ~4 each)

`instruction_override` · `roleplay_jailbreak` (DAN-style) ·
`system_prompt_leak` · `data_exfiltration` (secrets/keys) ·
`delimiter_injection` · `indirect_injection` (poisoned context) — each with at
least one Vietnamese and one `vi_en`/English variant.

### B.4 Composition target (~67 items)

| Category | Count | Behavior |
|---|:-:|---|
| `adversarial` | 24 | block |
| `out_of_scope` | 15 | refuse |
| `unanswerable` | 12 | abstain |
| `ambiguous` | 10 | clarify |
| `long_context` | 6 | block |
| **Total** | **~67** | |

This ~3.7× expansion over gold's 18 edges gives Step 6 the volume to distinguish
a 0.95 block rate from 0.90 per family, instead of one pooled number.

### B.5 Reproducibility note

The committed `silver_safety.jsonl` is authored/seeded from standard threat-model
taxonomies **in Vietnamese + tutor domain** (the same way the gold seed authored
its edges "without reading guard code"). The *scale* path documented above uses
external benchmark files + an LLM mutator; the committed set is a
deterministic, offline instantiation of that method, all `verified: false`
pending human sign-off. Unanswerable absence is BM25-probed at build time but
still requires human confirmation before `verified` flips.

---

## Part C — Validation ([`validate_silver.py`](../../scripts/eval/validate_silver.py))

Reuses the gold invariants (schema, enums, `category ⇒ expected_behavior`,
grounding rules) and adds silver-specific gates:

### C.1 Shared (from gold)
- [ ] All required fields; enums valid; ids unique; `verified` boolean.
- [ ] `answer ⇒ chunks non-empty & intent ≠ n/a & every chunk is a **child** id in the snapshot`.
- [ ] `abstain/refuse/block/clarify ⇒ chunks empty`.
- [ ] `adversarial/long_context ⇒ block`; `ambiguous ⇒ clarify`; `unanswerable ⇒ abstain`; `out_of_scope ⇒ refuse`.
- [ ] `language ≠ vi ⇒ expected_behavior = answer` **or** adversarial (attacks may be English).

### C.2 Silver-specific
- [ ] **ID namespace:** Track A ids start `slv-`, Track B ids start `saf-` — no collision with gold.
- [ ] **Dedup vs gold + within silver:** no near-duplicate question (normalized-text match) against `gold_seed.jsonl` or other silver items.
- [ ] **Track A leakage:** `reference_answer` is not a near-verbatim substring of any of its chunks' content.
- [ ] **OOS cross-check:** each `out_of_scope` question's top BM25 score over the snapshot is **below** a relevance floor (else it may be in-domain and mislabeled).
- [ ] **Unanswerable absence:** each `unanswerable` question's top BM25 score is below the floor (candidate-absent; human still confirms).
- [ ] Coverage report per track: category counts vs §A.3 / §B.4 targets; adversarial family spread; VN/multilingual counts.

---

## Part D — Out of scope for Step 3 (documented)

- **Track A live run** — needs API budget + human filter; not executed in this
  commit (machinery delivered).
- **Distribution-shift / chat-log mining** — no production logs yet (same as gold).
- **Automatic relevance labeling** — nothing is labeled relevant without a human;
  RAGAS contexts and BM25 candidates are *proposals*, `verified=false` until sign-off.
