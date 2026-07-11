# Difficulty Classification Rubric

The principles used to assign each Q&A record a `difficulty` of **easy**, **medium**,
or **hard**, and to decide which of those labels are trustworthy enough to keep.

- **Produced by:** Stage 5 — `scripts/pipeline/07_classify_difficulty.py`
- **Gated by:** Stage 6 — `scripts/pipeline/08_filter_confident.py`
- **Source of truth (code):** `lib/classify_difficulty.py` — the `_SYS` prompt, the
  `_FEWSHOT` anchors, and `_ordinal_confidence`. This document mirrors that code; if the
  two ever disagree, **the code wins** and this file should be corrected.

The records carry **no source-provided difficulty** — exams don't grade their own
questions on an easy/medium/hard scale — so difficulty is inferred by an LLM against
this rubric, then confidence-filtered before any label is trusted.

---

## 1. The guiding principle: cognitive demand, not surface cues

Difficulty is judged by **how much thinking it takes to solve the question**, not by how
the question looks. The single question to ask is:

> *What cognitive operation must the student perform to answer this?*

- **Recall** a memorized fact → easy
- **Do one thing** with knowledge → medium
- **Chain several dependent steps** → hard

Everything below is an elaboration of this one axis.

---

## 2. The three levels

### Easy — pure recall
Pure recall of a single fact or definition: *"what is X"*, true/false, identify-the-term,
or restating a definition. The answer is **memorized, not worked out**. There is **no
application and no reasoning**.

### Medium — one step of genuine thinking
**One** step of genuine thinking beyond recall — apply a concept to a concrete scenario,
plug into a single formula, compare/contrast two ideas, explain **why** something happens,
trace one algorithm on an input, or pick and justify an approach.

This is the **default** whenever the student must **do** something with knowledge rather
than merely state it, but the work is still short and self-contained.

### Hard — several chained steps
**Several** steps chained together — a multi-step calculation, a derivation or proof,
weighing trade-offs across multiple concepts, or reasoning where **each step depends on
the previous one**.

| Level | Cognitive operation | Test |
|-------|--------------------|------|
| **easy** | Retrieve | Could a student answer from memory alone, no working out? |
| **medium** | Apply / explain (1 step) | Must the student *do* one thing with the knowledge? |
| **hard** | Reason (multi-step) | Do multiple steps chain, each depending on the last? |

---

## 3. Calibration guidance (the classes are otherwise easy-biased)

Left unchecked, the model over-assigns **easy**. These rules push back:

- **Do NOT default to easy.** *"Explain"*, *"why"*, *"how would you"*, *"compare"*, *"what
  happens if"*, and *"apply"* questions are **at least medium**, even when the answer is
  short.
- **Reserve `easy` strictly for pure recall** with no reasoning. **Reserve `hard` strictly
  for genuinely multi-step work.** When a question sits between recall and multi-step work,
  it is **medium** — the middle is common, not rare.
- **`medium` is the default for the grey zone**, not a rare in-between.

---

## 4. What does *not* determine difficulty

These surface features are **explicitly ignored** — the model is told not to infer
difficulty from any of them:

- **Points** — a "10 points" question is not automatically harder than a "2 points" one.
- **Length** — a long, multi-part question can still be easy; a one-line question can be
  hard.
- **Number of sub-parts** — many sub-parts ≠ hard.
- **Question format alone** — the format (`short_answer`, `true_false`, `calculation`, …)
  is a hint, not the decision. Base the call on the **reasoning required**.

---

## 5. Worked examples (few-shot anchors)

One anchor per level. The **medium** anchor deliberately sits in the recall-vs-multi-step
grey zone the model tends to mislabel as easy. These are the exact examples injected into
the classifier prompt (`_FEWSHOT`).

**Easy** — *"Define the term 'deadlock' in an operating system."*
Pure recall of a definition; nothing is worked out.
→ `easy 0.90 / medium 0.10 / hard 0.00` → **easy**

**Medium** — *"Why does a hash table's average lookup time stay O(1) even as it fills up,
and what breaks that guarantee?"*
One step of genuine reasoning — explain *why*, and name the failure condition. Short, but
not recall.
→ `easy 0.15 / medium 0.75 / hard 0.10` → **medium**

**Hard** — *"Given a transaction schedule, prove whether it is conflict-serializable and,
if so, give an equivalent serial order."*
Several dependent steps: build the precedence graph, add conflict edges, test for a cycle,
then topologically sort.
→ `easy 0.00 / medium 0.20 / hard 0.80` → **hard**

---

## 6. Output: a calibrated distribution, not a bare label

The model returns a **full probability distribution** over the three levels (summing to
1.0), plus the argmax `label`. Expressing uncertainty as split mass is required, not
optional:

- Probabilities for easy / medium / hard **must sum to 1.0** (2 decimals).
- If **torn between two levels, split the mass** (e.g. `0.5 / 0.5`) rather than forcing
  1.0 onto one.
- Confident cases may approach `0.9+`.
- `label` = the highest-probability level; `highest_probability` = that maximum value.

**Self-consistency:** a single sample is noisy, so the classifier draws **k = 7** samples
at temperature > 0 and **averages the per-sample distributions** (Monte-Carlo averaging).
Unparseable samples are dropped from the average; if *every* sample fails, the record is
flagged (`_classify_failed` / `_error`) rather than silently labeled `null`.

---

## 7. Ordinal confidence — how a label earns trust

Difficulty is an **ordered** scale (`easy < medium < hard`). A naive confidence = "the
winning class's probability" structurally **punishes the middle class**: a question scored
`easy 0.04 / medium 0.60 / hard 0.36` is clearly *medium leaning hard* — the model is
unsure only by **one step** — yet its confidence looks like just 0.60.

So confidence is scored on the ordinal scale: the winning level's mass **plus half** the
mass of its **stronger adjacent** neighbour. Mass on the *far* level (real confusion)
still counts against it.

```
difficulty_confidence = P(winning level) + 0.5 × P(stronger adjacent level)

  easy   →  P(easy)   + 0.5 · P(medium)
  hard   →  P(hard)   + 0.5 · P(medium)
  medium →  P(medium) + 0.5 · max(P(easy), P(hard))

example:  easy 0.04 / medium 0.60 / hard 0.36   (label = medium)
        = 0.60 + 0.5 × max(0.04, 0.36)
        = 0.60 + 0.5 × 0.36  =  0.78
```

The half-weight (`NEIGHBOR_WEIGHT = 0.5` in `lib/classify_difficulty.py`) is empirical:
full weight makes almost everything pass (the gate stops discriminating); zero weight is
the naive metric that starves `medium`. `highest_probability` (the raw winning-class mass)
is kept separately for auditing.

---

## 8. The Stage 6 gate

Stage 6 (`08_filter_confident.py`) keeps only records whose **`difficulty_confidence`**
clears a cutoff — these are the labels safe to treat as ground truth (e.g. for
fine-tuning). Everything below the cutoff is set aside for human review, not thrown away.

- **Default cutoff:** `0.8` (override with `--min-confidence`).
- A record with no confidence or a failed classification counts as **low-confidence**.
- The same `split_by_confidence` helper is used by Stage 5 and Stage 6 so the two never
  drift apart.

```bash
# classify (Stage 5) then filter (Stage 6), keeping the low-confidence pile for review
python scripts/pipeline/run.py --dataset exams --stages 5 6 --keep-rejected --min-confidence 0.8
```

> `confident_llm.json` is intentionally **not** auto-merged into the training set — pick
> your own cutoff and merge deliberately.

---

## 9. Quick reference for a human reviewer

When auditing a label, apply the rubric yourself in this order:

1. **Is the answer pure recall of a fact/definition?** → easy. (Watch for "define",
   "what is", true/false — but confirm no reasoning is needed.)
2. **Does the student have to *do* one thing** — apply, explain *why*, compare, trace one
   pass, justify a choice? → medium. This is the default for anything past recall.
3. **Do multiple steps chain, each depending on the last** — derivation, proof, multi-step
   calc, trade-off across concepts? → hard.
4. **Ignore** points, length, sub-part count, and format when deciding.
5. If your judgment disagrees with a **confident** label, that's a rubric-drift signal
   worth logging.
