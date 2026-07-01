# Deep Learning Q&A Dataset

A curated dataset of **312 question-answer pairs** spanning deep learning, linear
algebra, and other STEM exam topics, built from Stanford CS230 exam papers, MIT
18.06 Linear Algebra exam papers, and GitHub interview question repositories.

---

## Dataset at a Glance

| | Count |
|---|---|
| Total Q&A pairs | 312 |
| With answers | 298 |
| With images | 24 |
| Labeled (gold difficulty) | 268 |
| Unlabeled (needs classification) | 30 |
| Rejected (no usable question/answer) | 14 |

**Difficulty distribution (gold-labeled set):**

| Easy | Medium | Hard |
|------|--------|------|
| 37   | 141    | 90   |

The records carry no source-provided difficulty, so they go through an additional
LLM-classification + confidence-filtering pass — see Stages 4–6 below — before
they're safe to treat as labels.

---

## Sources

| Source | Type | Records |
|--------|------|---------|
| Stanford CS230 — Fall 2018 exam | `stanford_exam` | 48 |
| Stanford CS230 — Winter 2019 exam | `stanford_exam` | 50 |
| Stanford CS230 — Fall 2019 exam | `stanford_exam` | 37 |
| Stanford CS230 — Winter 2020 exam | `stanford_exam` | 35 |
| Stanford CS230 — Fall 2020 exam | `stanford_exam` | 29 |
| Stanford CS230 — Winter 2021 exam | `stanford_exam` | 23 |
| MIT 18.06 Linear Algebra — Midterm 1 solutions | `stanford_exam` | 6 |
| MIT 18.06 Linear Algebra — Midterm 2 solutions | `stanford_exam` | 8 |
| MIT 18.06 Linear Algebra — Midterm 3 solutions | `stanford_exam` | 4 |
| MIT 18.06 Linear Algebra — Final exam answer key | `stanford_exam` | 28 |
| [youssefHosni/Data-Science-Interview-Questions-Answers](https://github.com/youssefHosni/Data-Science-Interview-Questions-Answers) | `github` | 44 |

The MIT 18.06 rows cover only 4 of the 8 raw exam PDFs for that course — the
remaining 4 are question-only papers whose answers live in a separate sibling file,
which the current per-file parser doesn't cross-link. `source_type` says
`stanford_exam` for these too; that field name predates this second exam-paper
source and just means "exam paper parsed by `parse_exam`," not literally Stanford.

---

## Record Schema

Stage 2 is **strictly Q&A extraction**. Each record in `dataset_qa_all.json`
follows this curated structure (difficulty fields are added later by Stage 5):

```json
{
  "id": 1,
  "uid": "b680f63acbe2",
  "source_origin": {
    "course": "6.830 Database Systems",
    "exam": "Fall 2008 Quiz I (Solutions)"
  },
  "topic": "Query Optimization",
  "sub_topic": "Selinger Optimizer Heuristics",
  "question_format": "fill_in_blank",
  "points": 6,
  "question": "...",
  "answer": "...",
  "images": [
    {
      "role": "question",
      "alt": "figure description",
      "src": "..._images/fig1.png",
      "kind": "local",
      "resolved": "..."
    }
  ]
}
```

**Field notes:**
- `id` — sequential integer (1..N) across the whole aggregated dataset
- `source_origin` — `{course, exam}`, parsed from the document title (falls back to the file id)
- `topic` — broad subject area; `sub_topic` — the specific concept the question tests (more granular than `topic`). Stage 2 predicts these free-form; **Stage 3 normalizes them onto a fixed taxonomy** (keeping the originals as `topic_raw` / `sub_topic_raw`)
- `question_format` — a short label for how it's answered (`short_answer`, `fill_in_blank`, `true_false`, `calculation_justification`, `schedule_analysis`, ...)
- `points` — the explicit "N points" marker for the question, grounded against the source text (else `null`); never guessed
- `images[].role` — `"question"` | `"answer"` | `"context"`; `images[].kind` — `"local"` (downloaded, relative path) | `"url"` (remote)
- **Added later by Stage 5/6** (`labeled_llm.json`, `confident_llm.json`): `difficulty`, `difficulty_confidence` (an **ordinal** score — the winning level's mass plus half its stronger adjacent neighbour, so `medium` isn't penalised for splitting mass with a neighbour), `highest_probability` (raw winning-class mass, for auditing), `difficulty_probs`, `label_source` — see those stages for details

**Additional field on Stage 5/6 output** (`labeled_llm.json`, `confident_llm.json`) — not present on gold records:
- `_classify_failed` / `_error` — present only when every sample for a record failed to produce a usable label (e.g. the configured model wasn't pulled); surfaces the actual cause instead of a silent `null`

---

## Pipeline

Source PDFs can be discovered automatically (Stage 0) and are then processed through
six stages for the exams dataset:

```
MIT OCW search →  data/{exams,documents}/01_raw/
   (Stage 0)

data/exams/01_raw/   →  02_standardized/  →  03_aggregated/      →  04_normalized/             →  05_curated/         →  06_llm_labeled/     →  07_confident/
  PDFs + .md             clean Markdown        dataset_qa_all.json     dataset_qa_normalized.json     cleaned.json            labeled_llm.json       confident_llm.json
                         + local images                                (canonical topic/sub_topic)    rejected.json
```

| Stage | Script | What it does |
|-------|--------|--------------|
| 0  | `scripts/pipeline/00_scrape_mit_ocw.py` | Search MIT OpenCourseWare, pick a course, scrape its sidebar for resource sections, and download PDFs — routed by section keyword into `data/documents/01_raw/<course_slug>/` (lecture notes, readings, ...) or `data/exams/01_raw/<course_slug>/` (exams, quizzes, assignments, ...) |
| 1a | `scripts/pipeline/01_pdf_to_md.py` | Convert PDFs → Markdown via Marker (with optional LLM math repair); move stray `.md` files |
| 1b | `scripts/pipeline/02_postprocess_md.py` | Fix Marker artifacts: code-block fences, inline math, encoding mojibake, **spaced-out LaTeX** (`X _ { \mathrm { t r a i n } }` → `X_{\mathrm{train}}`), **raw `<html><table>` → Markdown tables**, and stripping **exam page-break/footer boilerplate** (`# Extra Page … # END OF PAPER`) before it concatenates onto answers |
| 1c | `scripts/pipeline/03_download_images.py` | Download remote images and rewrite links to local paths |
| 2  | `scripts/pipeline/04_build_qa_dataset.py` | Parse all Markdown files → unified JSON schema (auto-detects exam vs GitHub format; LLM fallback uses a cheap OpenAI model, no GPU) |
| 3  | `scripts/pipeline/05_normalize_topics.py` | Map free-form `topic`/`sub_topic` onto a fixed curated taxonomy (4 topics, each with an **expanded** set of canonical sub_topics) via an LLM (cheap OpenAI model, no GPU); preserves the originals as `topic_raw`/`sub_topic_raw`, attaches a labeling probability (`topic_confidence`, `sub_topic_confidence`, `label_confidence`), and splits on `--min-confidence` (default `0.7`) into a confident file + a low-confidence review file, plus a `dataset_qa_subtopic_review.json` side view isolating records whose `sub_topic_confidence` alone is low (likely taxonomy gaps) |
| 4  | `scripts/pipeline/06_clean.py` | Clean records and deduplicate into a single `cleaned.json` (records have no source difficulty, so there's no label split); broken records go to `rejected.json` |
| 5  | `scripts/pipeline/07_classify_difficulty.py` | Classify `cleaned.json` with a cheap OpenAI model by default (no GPU; `--backend ollama` for a local model), using self-consistency sampling (default `--k 7`) over a rubric with few-shot anchors; reports an **ordinal** `difficulty_confidence` (see schema notes) and folds in the confidence split at `--min-confidence` (default `0.7`); checkpoints + resumes |
| 6  | `scripts/pipeline/08_filter_confident.py` | Keep only Stage 5 records with `difficulty_confidence` above a cutoff (default `0.8`) — these are the ones safe to treat as a label |

After the last stage finishes, `run.py` writes a Markdown summary to
`report/pipeline_report.md` with the document / record counts produced at each step.

---

## Techniques Applied

This section explains the machine-learning / NLP techniques behind the pipeline and
*why* each is used — the design decisions, not just the mechanics.

### 1. LLM-based information extraction (Stage 2)
Exam PDFs become clean Markdown, then a large language model reads that free text and
returns **structured JSON** against a fixed schema (question, answer, topic, points,
`question_format`, …). Rather than brittle regular expressions, the model handles the
wide variety of exam layouts. `question_format` is constrained to a **closed
vocabulary** (e.g. `short_answer`, `true_false`, `calculation`) and the model reports a
probability for each format, so we know how sure it was.

### 2. Label normalization onto a controlled taxonomy (Stage 3)
Stage 2 predicts topics *free-form*, so near-duplicates pile up ("Query Optimization",
"Dynamic Query Optimization", "Adaptive Query Processing" are all one concept). Stage 3
maps every record onto a **fixed taxonomy** of 4 topics, each with a curated list of
sub-topics. Two techniques keep this cheap and safe:
- **Deduplicated mapping (caching):** we collect the *distinct* `(course, topic,
  sub_topic)` triples, ask the LLM to map each one **once**, then broadcast the result
  to every record that shares it — far fewer API calls than mapping row by row.
- **Snap-to-vocabulary validation:** the model's answer is checked (case-insensitively)
  against the allowed labels; anything off-list is snapped to a safe default and its
  confidence forced to 0, so an invalid label can never leak downstream.

The taxonomy was **expanded** this iteration (≈8 → ≈13 sub-topics per topic) because a
too-coarse taxonomy forces questions into ill-fitting buckets and lowers confidence.

### 3. Confidence-gated (selective) labeling (Stages 3 & 5)
The model reports a probability with every label; records are then **split on a
threshold** into a *confident* set (trusted automatically) and a *low-confidence* set
(set aside for human review). This is the classic **selective-prediction /
human-in-the-loop** idea: automate the easy cases, escalate the uncertain ones.
- Stage 3 gates on `label_confidence = min(topic_confidence, sub_topic_confidence)` — a
  label is only as trustworthy as its weakest part.
- A `dataset_qa_subtopic_review.json` side view isolates records where the *sub-topic*
  specifically was uncertain, which points to **gaps in the taxonomy** (a sub-topic that
  should be added) rather than just noisy individual records.

### 4. Self-consistency sampling (Stage 5)
A single LLM answer is noisy. Instead we query the classifier **k = 7 times** at a
non-zero temperature and **average the per-sample probability distributions**
(Monte-Carlo averaging / "self-consistency"). Averaging cancels random per-sample
variation and yields a steadier, better-calibrated easy/medium/hard estimate than any
one greedy answer.

### 5. Calibrated distributions + rubric + few-shot prompting (Stage 5)
The prompt does three things to make the numbers meaningful:
- asks for a **full probability distribution** over easy/medium/hard that sums to 1 (not
  just a single label), so genuine uncertainty is expressed as split mass;
- gives an explicit **rubric** defining each level by *cognitive demand* (recall vs.
  single-step application vs. multi-step reasoning), not by surface cues like length;
- includes a few **worked examples** (**few-shot** anchoring), which sharpens the
  easy/medium/hard boundaries the model would otherwise draw inconsistently.

### 6. Ordinal-aware confidence — the key insight (Stage 5)
Difficulty is an **ordered** scale: `easy < medium < hard`. A naive confidence = "the
winning class's probability" unfairly punishes the **middle class**: a question scored
`easy 0.04 / medium 0.60 / hard 0.36` is clearly "medium leaning hard" — the model is
only unsure by *one step* — yet its confidence looks like just 0.60 and it gets filtered
out. Splitting mass with an **adjacent** level is near-agreement, not confusion.

So we score confidence on the ordinal scale: the winning level's mass **plus half** the
mass of its stronger neighbour, and mass on the *far* level (real confusion) still
counts against it:

```
difficulty_confidence = P(winning level) + 0.5 × P(stronger adjacent level)

example:  easy 0.04 / medium 0.60 / hard 0.36   (label = medium)
        = 0.60 + 0.5 × max(0.04, 0.36)
        = 0.60 + 0.5 × 0.36  =  0.78   → now clears the 0.70 gate
```

The half-weight (`NEIGHBOR_WEIGHT = 0.5` in `lib/classify_difficulty.py`) was chosen
empirically: full weight makes almost everything pass (the gate stops discriminating),
zero weight is the naive metric that starves `medium`.

**Effect (validation on a 39-record sample):** sharpening the rubric moved `medium` from
a near-empty class to the plurality label (**19/39**); switching the gate from naive
max-probability to ordinal confidence raised the count of *confident* `medium` records
from **3 → 18** — without loosening the standard for the easy/hard classes.

### 7. Reliability engineering (Stages 2, 3, 5)
- **Checkpoint / resume:** long LLM runs save progress after every batch, so a dropped
  connection or token limit resumes instead of restarting.
- **Preflight check (Stage 5):** one test call verifies the model/key work *before*
  spending on the full run, so a misconfiguration fails fast and loudly instead of
  silently producing empty labels.

---

## How to Run

### Prerequisites

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

The LLM stages (2 extraction, 3 topic-normalization, 5 difficulty) default to a
cheap OpenAI model (`gpt-4o-mini`, no GPU) — set your key:

```bash
echo "OPENAI_API_KEY=your_key_here" >> .env
```

For Stage 1 PDF conversion, set a Gemini API key (recommended) or use Ollama:

```bash
echo "GOOGLE_API_KEY=your_key_here" >> .env
```

Optional — to run Stages 2/3/5 against a local model instead of OpenAI, install
[Ollama](https://ollama.com), pull a model, and pass `--stageN-backend ollama`:

```bash
ollama pull deepseek-r1:8b   # or a larger size if you have the GPU headroom
```

### Run the full pipeline

```bash
# Interactive — prompts you to pick dataset, stage(s), and folder
python scripts/pipeline/run.py

# Stage 0 — search MIT OCW interactively, download PDFs, then carry on as usual
python scripts/pipeline/run.py --scrape

# Stage 0 non-interactive (keyword or a pasted course URL), straight into exams stage 1
python scripts/pipeline/run.py --keyword "deep learning" --dataset exams --stages 1 --folder deep_learning

# Exams dataset, all stages, specific folder
python scripts/pipeline/run.py --dataset exams --stages all --folder deep_learning

# Only stages 2 and 3 (skip PDF conversion)
python scripts/pipeline/run.py --dataset exams --stages 2 3

# Stage 1 options
python scripts/pipeline/run.py --dataset exams --stages 1 --folder deep_learning --llm gemini --force

# Stage 5 (classify) then Stage 6 (filter), keeping the low-confidence records for inspection
python scripts/pipeline/run.py --dataset exams --stages 5 6 --keep-rejected --min-confidence 0.8
```

**Common flags:**

| Flag | Applies to | Description |
|------|-----------|-------------|
| `--dataset documents\|exams` | — | Which dataset to process (skips the dataset menu) |
| `--stages 1 2 3 4 5 6` or `all` | — | Which stages to run (skips interactive menu) |
| `--scrape` | Stage 0 | Search & download MIT OCW PDFs into `01_raw` before processing (either dataset) |
| `--keyword KEYWORD` | Stage 0 | MIT OCW search keyword or course URL (skips the prompt; implies `--scrape`) |
| `--folder NAME` | Stage 1 | Process one subfolder of `data/exams/01_raw` |
| `--all` | Stage 1 | Process all subfolders |
| `--force` | Stage 0, 1 & 5 | Re-download PDFs / re-do existing outputs / reclassify every record |
| `--llm gemini\|ollama\|openai\|none` | Stage 1 | LLM backend for math repair |
| `--stage2-backend openai\|ollama` | Stage 2 | Extraction backend (default `openai`, local/no-GPU) |
| `--stage2-model MODEL` | Stage 2 | Model name (default `gpt-4o-mini` for openai) |
| `--stage3-backend openai\|ollama` | Stage 3 | Topic-normalization backend (default `openai`, local/no-GPU) |
| `--stage3-model MODEL` | Stage 3 | Model name (default `gpt-4o-mini` for openai) |
| `--stage5-backend openai\|ollama` | Stage 5 | Difficulty-classification backend (default `openai`, no-GPU) |
| `--stage5-model MODEL` | Stage 5 | Model name (default `gpt-4o-mini` for openai) |
| `--no-images` | Stage 1 | Skip remote image download |
| `--no-zip` | Stage 1 | Skip intermediate zip |
| `--keep-rejected` | Stage 4, 5 & 6 | Also write the discarded / low-confidence records (`rejected.json` / `low_confidence_llm.json`) |
| `--min-confidence FLOAT` | Stage 2, 3, 5 & 6 | Confidence cutoff — defaults `0.8` for Stages 2 & 6, `0.7` for Stages 3 & 5. Stage 2 splits on `question_format_confidence`, Stage 3 on `label_confidence`, Stages 5 & 6 on `difficulty_confidence` (ordinal for Stage 5) |

### Backends — no GPU required

Every LLM stage runs locally against a cheap OpenAI model by default (key from
`.env`; the default is `gpt-4o-mini` — see the bake-off in
`eval/data/stage2_model_eval.md`). The old Kaggle-T4 notebooks have been retired.
Pass `--stageN-backend ollama` (Stages 2/3/5) if you'd rather score with a local
Ollama model you're already serving.

---

## Output Files

| File | Description |
|------|--------------|
| `data/exams/02_standardized/<course_slug>/*.md` | Clean Markdown, one file per source |
| `data/exams/02_standardized/<course_slug>/*_images/` | Downloaded figures |
| `data/exams/03_aggregated/dataset_qa_all.json` | All 312 records, unified schema |
| `data/exams/04_normalized/dataset_qa_normalized.json` | Stage 3 output — records with `topic`/`sub_topic` snapped to the curated taxonomy (originals kept as `topic_raw`/`sub_topic_raw`) whose `label_confidence` ≥ threshold (default `0.7`) → feeds Stage 4 |
| `data/exams/04_normalized/dataset_qa_low_confidence.json` | Stage 3's low-confidence split (`label_confidence` < threshold) → review before trusting the label |
| `data/exams/04_normalized/dataset_qa_subtopic_review.json` | Stage 3 side view — records whose `sub_topic_confidence` alone is below threshold (topic may be fine); flags where the taxonomy likely needs a new sub_topic |
| `data/exams/05_curated/cleaned.json` | Cleaned, de-duplicated records (no source difficulty) → Stage 5 input |
| `data/exams/05_curated/rejected.json` | Records too broken to use (only written with `--keep-rejected`) → inspection only |
| `data/exams/06_llm_labeled/labeled_llm.json` | Stage 5 output — every cleaned record, with `difficulty` + `difficulty_confidence` |
| `data/exams/07_confident/confident_llm.json` | Stage 6 output — only records that cleared the confidence cutoff → safe to merge into fine-tuning |
| `data/exams/07_confident/low_confidence_llm.json` | Stage 6's discard pile (only written with `--keep-rejected`) → inspection only |
| `report/pipeline_report.md` | Run summary written after the final stage — document/record counts produced at each step |

`confident_llm.json` is intentionally **not** auto-merged into the training set — decide
your own confidence cutoff and merge deliberately.

---

## Project Structure

```
scripts/
├── pipeline/                                  # the data-processing pipeline
│   ├── run.py                                 # pipeline orchestrator
│   ├── 00_scrape_mit_ocw.py                   # stage 0: search MIT OCW, download PDFs into 01_raw
│   ├── 01_pdf_to_md.py                        # stage 1a: PDF → Markdown
│   ├── 02_postprocess_md.py                   # stage 1b: fix Marker artifacts
│   ├── 03_download_images.py                  # stage 1c: localise images
│   ├── 04_build_qa_dataset.py                 # stage 2: Markdown → JSON (cheap OpenAI model, no GPU)
│   ├── 05_normalize_topics.py                 # stage 3: snap topic/sub_topic to the curated taxonomy (LLM, no GPU)
│   ├── 06_clean.py                            # stage 4: clean, deduplicate
│   ├── 07_classify_difficulty.py             # stage 5: LLM difficulty classification (cheap OpenAI model, no GPU)
│   └── 08_filter_confident.py                 # stage 6: keep only high-confidence LLM labels
├── hooks/                                     # AI activity logging
└── setup/                                     # project setup scripts

lib/
├── qa_ingest.py              # multi-source Markdown parser (exam + GitHub adapters)
└── classify_difficulty.py    # Stage 5's self-consistency difficulty classifier

data/exams/
├── 01_raw/                   # input: PDFs and raw .md files
├── 02_standardized/          # stage 1 output: clean Markdown + images
├── 03_aggregated/            # stage 2 output: dataset_qa_all.json
├── 04_normalized/            # stage 3 output: dataset_qa_normalized.json
├── 05_curated/               # stage 4 output: cleaned / rejected
├── 06_llm_labeled/           # stage 5 output: labeled_llm.json
└── 07_confident/             # stage 6 output: confident_llm.json

report/
└── pipeline_report.md        # per-stage document/record counts (written after the final stage)
```
