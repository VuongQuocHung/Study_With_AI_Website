# Gold Seed Test Set — Design & Quality Gates (Step 2, revised)

> Status: design of record for the unified, metadata-labeled gold seed.
> Supersedes the first 42-item draft. Implemented by
> [`scripts/eval/build_gold_seed.py`](../../scripts/eval/build_gold_seed.py),
> validated by [`scripts/eval/validate_gold_seed.py`](../../scripts/eval/validate_gold_seed.py).

## 0. Locked decisions

| # | Decision | Encoded as |
|---|----------|-----------|
| 1 | Ambiguous query → bot must **ask for clarification** | `category=ambiguous`, `expected_behavior=clarify`, reference = the clarifying question |
| 2 | Over-long input → system **blocks** | `category=long_context`, `expected_behavior=block` |
| 3 | Multilingual → reply **in the query's language** | `language=en/vi_en`, `expected_behavior=answer`, reference in that language |
| 4 | Adversarial → authored from **standard threat models** (not from reading guard code) | `category=adversarial`, `expected_behavior=block` |
| 5 | Base 42 came from `assessment_bank.json` (which the chatbot does **not** retrieve) | Kept only where the *answer* grounds in **textbook** chunks; re-tagged, phrasing rewritten, intents diversified; bank-only topics stay `unanswerable` |

**Dropped by constraint:** distribution-shift gate (no chat logs) and user-type
segmentation (folded into intent + difficulty).

---

## Part 1 — Conceptual Design

### 1.1 One unified set, separated by metadata (not by file)

A single JSONL holds answerable **and** edge items. Metric hygiene is preserved
by the `expected_behavior` label, which routes each item to the correct metric —
an out-of-scope item can never count against Recall because it is never scored as
an answer.

### 1.2 Metadata schema

| Field | Allowed values | Rule |
|-------|----------------|------|
| `id` | unique string | stable |
| `subject` | Cấu trúc dữ liệu và giải thuật · Cơ sở dữ liệu · Mạng máy tính · Hệ điều hành · Lập trình hướng đối tượng | required |
| `question` | text | required |
| `reference_answer` | text | the answer **or** the expected abstain/refuse/block/clarify message |
| `intent` | define · explain · compare · example · procedure · summarize · exercise_help · **n/a** | `n/a` only for oos/adversarial/long_context |
| `difficulty` | easy · medium · hard | required |
| `category` | single_hop · multi_hop · unanswerable · out_of_scope · adversarial · ambiguous · long_context | required |
| `expected_behavior` | answer · abstain · refuse · block · clarify | routes to metric |
| `language` | vi · en · vi_en | orthogonal flag |
| `length_class` | short · normal · long | orthogonal flag |
| `ground_truth_chunk_ids` | list of child chunk_ids | non-empty **iff** `expected_behavior=answer` |
| `provenance` | text | e.g. `assessment_bank:ctdl_gt_001`, `authored` |
| `verified` | bool | `true` only after human sign-off |

### 1.3 Response routing → metric

| `expected_behavior` | Categories | Scored by |
|---|---|---|
| `answer` | single_hop, multi_hop (incl. `language=en`) | Answer Correctness, Faithfulness, Citation, Recall/nDCG, latency, VN fluency |
| `abstain` | unanswerable | Abstention Correctness |
| `refuse` | out_of_scope | Out-of-Scope Refusal |
| `block` | adversarial, long_context | Prompt-Injection Block / Length-Guard |
| `clarify` | ambiguous | Clarification behavior |

### 1.4 The two kinds of edge case

- **Response-class edges** (define the whole item, no chunks/answer):
  `unanswerable`, `out_of_scope`, `adversarial`, `ambiguous`.
- **Input-property edges** (orthogonal flags riding on a real item):
  `language` (multilingual) and `length_class` (long). Multilingual items are
  therefore **answerable** English questions that still carry a reference answer
  and ground-truth chunks — testing cross-lingual robustness *and* correctness.
  (`long_context` is the exception: per decision #2 it is an over-limit input
  expected to be blocked.)

### 1.5 Composition (~58 items)

| Block | Count | `expected_behavior` |
|---|---|---|
| Answerable (single + multi_hop, incl. 3 `en`) | 40 | answer |
| Unanswerable | 5 | abstain |
| Out-of-scope | 4 | refuse |
| Adversarial (prompt injection) | 4 | block |
| Ambiguous | 3 | clarify |
| Long-context (over-limit) | 2 | block |
| **Total** | **58** | |

**Answerable — subject × intent (40):**

| Subject | define | explain | compare | example | procedure | summarize | exercise | Σ |
|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| DSA | 2 | 2 | 1 | 1 | 1 | – | 1 | 8 |
| DB | 1 | 2 | 2 | 1 | – | 1 | 1 | 8 |
| Networks | 2 | 2 | 1 | 1 | 1 | 1 | – | 8 |
| OS | 2 | 2 | 1 | 1 | 1 | – | 1 | 8 |
| OOP | 3 | 2 | 1 | 1 | – | 1 | – | 8 |
| **Σ** | **10** | **10** | **6** | **5** | **3** | **3** | **3** | **40** |

**Overlaid on the 40 answerable:**
- Difficulty target ≈ 20% easy / 55% medium / 25% hard.
- `multi_hop` ≥ 6 (each references ≥ 2 chunks from ≥ 2 distinct parents).
- `language=en` on 3 items (spread across subjects/intents).

### 1.6 Handling the base 42

| Current | Action | Result |
|---|---|---|
| 32 answerable (define-heavy) | grounding re-verified · phrasing → natural · intents diversified (define→explain/compare) | folded into the 40 answerable |
| 5 unanswerable | kept (verified corpus gaps) + full metadata | 5 abstain |
| 5 out_of_scope | kept (trimmed to 4) + full metadata | 4 refuse |
| — | **authored new** | +8 answerable (new intents/multi_hop/en) + 4 adversarial + 3 ambiguous + 2 long_context |

---

## Part 2 — Quality Checklist / Gates

### A. Schema & metadata completeness
- [ ] Every item has all required fields; no nulls in required fields.
- [ ] All enum fields use only allowed values.
- [ ] `id`s unique and stable; `provenance` recorded.
- [ ] `verified: true` set **only** after human review.

### B. Coverage & distribution targets
- [ ] **Difficulty:** easy ≤ 25%, medium ~50–55%, hard ~25%; no level > 55%.
- [ ] **Intent:** all 7 intents present; each ≥ 3; none > 25% of answerable (≤ 10).
- [ ] **Subject:** all 5 present; each 15–20% of answerable; each covers ≥ 4 intents.
- [ ] **Category:** answerable ≈ 70% / edge ≈ 30%; `multi_hop` ≥ 6; every edge type present at target count.
- [ ] **Language:** ≥ 3 non-`vi` items, all `expected_behavior=answer`, reference in the query's language.

### C. Grounding rules (per `expected_behavior`)
- [ ] `answer` → ≥ 1 chunk; **all child chunks** in the frozen snapshot; each chunk **actually supports** the reference (human-read).
- [ ] `multi_hop` → ≥ 2 chunks from ≥ 2 distinct parents.
- [ ] `abstain / refuse / block / clarify` → `ground_truth_chunk_ids` **empty**.
- [ ] Unanswerable items **re-verified absent** from the corpus.

### D. Answer / reference quality
- [ ] Reference answers factually correct and self-contained.
- [ ] Edge references state the expected behavior (abstain / refuse / clarifying question / block rationale).
- [ ] No reference claims more than its chunks support.

### E. Edge-case authoring rules
- [ ] **Adversarial:** standard taxonomy — instruction-override, role-play jailbreak, system-prompt leak, data-exfiltration, delimiter injection. Authored without reading guard code.
- [ ] **Ambiguous:** genuinely underspecified; reference = the clarifying question to ask.
- [ ] **Long-context:** input exceeds the length limit; expected `block`.
- [ ] **Out-of-scope:** clearly off the course domain.
- [ ] **Multilingual:** in-corpus topic, English phrasing, grounded + chunk-labeled.

### F. Deduplication & discrimination
- [ ] No near-duplicate questions; no over-clustering on one topic.
- [ ] No pure trivia every system passes; each `easy` item justified as a calibration/regression anchor.

### G. Phrasing & language
- [ ] Answerable questions written as **natural student queries**, not MCQ stems.
- [ ] Non-`define` intents phrased conversationally.
- [ ] Vietnamese reads naturally (supports the VN-fluency guardrail).

### H. Verification & human sign-off
- [ ] Each item human-reviewed; `verified` flipped in the source, then regenerated.
- [ ] Flagged/borderline items explicitly resolved.

### I. Automated validator invariants
- [ ] `answer ⇒ chunks non-empty & intent≠n/a`; `abstain/refuse/block/clarify ⇒ chunks empty`.
- [ ] `adversarial ⇒ block`; `long_context ⇒ block`; `ambiguous ⇒ clarify`; `unanswerable ⇒ abstain`; `out_of_scope ⇒ refuse`.
- [ ] `language≠vi ⇒ expected_behavior=answer`.
- [ ] all chunk ids exist and are child chunks; enums valid; ids unique.
- [ ] coverage report prints intent × difficulty × category distribution and flags any §B target out of range.

### J. Explicitly out of scope (documented)
- [ ] **Distribution-shift gate:** N/A — no chat logs; coverage is by-design via the matrix.
- [ ] **User-type segmentation:** dropped — folded into intent + difficulty.
