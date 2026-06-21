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

The 30 unlabeled records (GitHub source, no source-provided difficulty) go through
an additional LLM-classification + confidence-filtering pass — see Stages 4 and 5
below — before they're safe to treat as labels.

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

Each record in `dataset_qa_all.json` follows this structure:

```json
{
  "id": "cs230exam_fall18_soln_001",
  "uid": "b680f63acbe2",
  "source_origin": {
    "title": "CS230 Fall 2018",
    "source_type": "stanford_exam",
    "repo": null,
    "url": null,
    "section": "Convolutional Neural Networks",
    "display": "CS230 Fall 2018 (Stanford Exam)"
  },
  "topic": "Convolutional Neural Networks",
  "sub_label": "Q1a",
  "question_format": "short_answer",
  "points": 5,
  "difficulty": "Medium",
  "difficulty_confidence": 1.0,
  "difficulty_votes": {"Easy": 0.0, "Medium": 1.0, "Hard": 0.0},
  "question": "...",
  "answer": "...",
  "images": [
    {
      "role": "question",
      "alt": "figure description",
      "src": "cs230exam_fall18_soln_images/fig1.png",
      "kind": "local",
      "resolved": "..."
    }
  ]
}
```

**Field notes:**
- `source_origin.source_type` — `"stanford_exam"` | `"github"`
- `difficulty` — `"Easy"` / `"Medium"` / `"Hard"` for exam records; `null` for GitHub records until Stage 4 classifies them
- `difficulty_confidence` — `1.0` for a gold (source-provided) label, since it's not a guess; `null` until Stage 4 classifies an unlabeled record; then the self-consistency vote-share (0–1) across `k` resampled classifications — this is what Stage 5 filters on, not a verbalized model confidence
- `difficulty_votes` — full per-class vote-share breakdown (`{"Easy": ..., "Medium": ..., "Hard": ...}`); `1.0`/`0.0` one-hot for gold labels, `null` until classified, vote shares after Stage 4
- `images[].role` — `"question"` | `"answer"` | `"context"`
- `images[].kind` — `"local"` (downloaded, relative path) | `"url"` (remote)
- `label_source` — `"gold"` for human-labeled records, `"llm"` once Stage 4 has classified a record, `null` if still unclassified

**Additional field on Stage 4/5 output** (`labeled_llm.json`, `confident_llm.json`) — not present on gold records:
- `_classify_failed` / `_error` — present only when every sample for a record failed to produce a usable label (e.g. the configured model wasn't pulled); surfaces the actual cause instead of a silent `null`

---

## Pipeline

Source PDFs can be discovered automatically (Stage 0) and are then processed through
five stages for the exams dataset:

```
MIT OCW search →  data/{exams,documents}/01_raw/
   (Stage 0)

data/exams/01_raw/   →  02_standardized/  →  03_aggregated/      →  04_curated/         →  05_llm_labeled/     →  06_confident/
  PDFs + .md             clean Markdown        dataset_qa_all.json     labeled.json            labeled_llm.json       confident_llm.json
                         + local images                                unlabeled.json
                                                                        rejected.json
```

| Stage | Script | What it does |
|-------|--------|--------------|
| 0  | `scripts/00_scrape_mit_ocw.py` | Search MIT OpenCourseWare, pick a course, scrape its sidebar for resource sections, and download PDFs — routed by section keyword into `data/documents/01_raw/<course_slug>/` (lecture notes, readings, ...) or `data/exams/01_raw/<course_slug>/` (exams, quizzes, assignments, ...) |
| 1a | `scripts/01_pdf_to_md.py` | Convert PDFs → Markdown via Marker (with optional LLM math repair); move stray `.md` files |
| 1b | `scripts/02_postprocess_md.py` | Fix Marker artifacts: code-block fences, inline math, encoding mojibake, **spaced-out LaTeX** (`X _ { \mathrm { t r a i n } }` → `X_{\mathrm{train}}`), **raw `<html><table>` → Markdown tables**, and stripping **exam page-break/footer boilerplate** (`# Extra Page … # END OF PAPER`) before it concatenates onto answers |
| 1c | `scripts/03_download_images.py` | Download remote images and rewrite links to local paths |
| 2  | `scripts/04_build_qa_dataset.ipynb` | Parse all Markdown files → unified JSON schema (auto-detects exam vs GitHub format) |
| 3  | `scripts/05_clean_split.py` | Clean records, deduplicate, split into labeled / unlabeled / rejected |
| 4  | `scripts/06_classify_difficulty.py` | Classify `unlabeled.json` via a local Ollama model (self-consistency sampling for a confidence score); checkpoints + resumes, since this is the slow, expensive stage |
| 5  | `scripts/07_filter_confident.py` | Keep only Stage 4 records with `difficulty_confidence` above a cutoff (default `0.8`) — these are the ones safe to treat as a label |

**Stage 4 also has a `.ipynb` twin** (`06_classify_difficulty.ipynb`) for Kaggle: it
bootstraps Ollama on Kaggle's GPUs (install, start the server, pull the model) and
can be run interactively. `run.py` drives the `.py` version directly instead,
because `nbconvert`-executed notebooks don't stream progress to the terminal —
the `.py` script does, live, since Stage 4 can take a long time.

---

## How to Run

### Prerequisites

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

For Stage 1 PDF conversion, set a Gemini API key (recommended) or use Ollama:

```bash
echo "GOOGLE_API_KEY=your_key_here" >> .env
```

For Stage 4 difficulty classification, install [Ollama](https://ollama.com) and pull
a model:

```bash
ollama pull deepseek-r1:8b   # or a larger size if you have the GPU headroom
```

### Run the full pipeline

```bash
# Interactive — prompts you to pick dataset, stage(s), and folder
python scripts/run.py

# Stage 0 — search MIT OCW interactively, download PDFs, then carry on as usual
python scripts/run.py --scrape

# Stage 0 non-interactive (keyword or a pasted course URL), straight into exams stage 1
python scripts/run.py --keyword "deep learning" --dataset exams --stages 1 --folder deep_learning

# Exams dataset, all stages, specific folder
python scripts/run.py --dataset exams --stages all --folder deep_learning

# Only stages 2 and 3 (skip PDF conversion)
python scripts/run.py --dataset exams --stages 2 3

# Stage 1 options
python scripts/run.py --dataset exams --stages 1 --folder deep_learning --llm gemini --force

# Stage 4 (classify) then Stage 5 (filter), keeping the low-confidence records for inspection
python scripts/run.py --dataset exams --stages 4 5 --keep-rejected --min-confidence 0.8
```

**Common flags:**

| Flag | Applies to | Description |
|------|-----------|-------------|
| `--dataset documents\|exams` | — | Which dataset to process (skips the dataset menu) |
| `--stages 1 2 3 4 5` or `all` | — | Which stages to run (skips interactive menu) |
| `--scrape` | Stage 0 | Search & download MIT OCW PDFs into `01_raw` before processing (either dataset) |
| `--keyword KEYWORD` | Stage 0 | MIT OCW search keyword or course URL (skips the prompt; implies `--scrape`) |
| `--folder NAME` | Stage 1 | Process one subfolder of `data/exams/01_raw` |
| `--all` | Stage 1 | Process all subfolders |
| `--force` | Stage 0, 1 & 4 | Re-download PDFs / re-do existing outputs / reclassify every record |
| `--llm gemini\|ollama\|openai\|none` | Stage 1 | LLM backend for math repair |
| `--no-images` | Stage 1 | Skip remote image download |
| `--no-zip` | Stage 1 | Skip intermediate zip |
| `--keep-rejected` | Stage 3 & 5 | Also write the discarded records (`rejected.json` / `low_confidence_llm.json`) |
| `--min-confidence FLOAT` | Stage 5 | Minimum `difficulty_confidence` to keep a record (default: `0.8`) |

### Run on Kaggle

Both `scripts/04_build_qa_dataset.ipynb` and `scripts/06_classify_difficulty.ipynb`
are Kaggle-ready (the latter needs a GPU accelerator for the Ollama model). Push with:

```bash
kaggle kernels push -p scripts/
```

Kernel config is in `scripts/kernel-metadata.json` (Stage 2) and
`scripts/kernel-metadata.classify-difficulty.json` (Stage 4) — note Kaggle's CLI
requires the file to be named exactly `kernel-metadata.json`, so copy whichever one
you're pushing into place first. Both notebooks auto-detect the environment
(`IS_KAGGLE`) and adjust paths accordingly.

---

## Output Files

| File | Description |
|------|--------------|
| `data/exams/02_standardized/<course_slug>/*.md` | Clean Markdown, one file per source |
| `data/exams/02_standardized/<course_slug>/*_images/` | Downloaded figures |
| `data/exams/03_aggregated/dataset_qa_all.json` | All 312 records, unified schema |
| `data/exams/04_curated/labeled.json` | 268 records with gold difficulty labels → fine-tuning |
| `data/exams/04_curated/unlabeled.json` | 30 records without labels → Stage 4 input |
| `data/exams/04_curated/rejected.json` | 14 records too broken to use → inspection only |
| `data/exams/05_llm_labeled/labeled_llm.json` | Stage 4 output — every unlabeled record, with `difficulty` + `difficulty_confidence` |
| `data/exams/06_confident/confident_llm.json` | Stage 5 output — only records that cleared the confidence cutoff → safe to merge into fine-tuning |
| `data/exams/06_confident/low_confidence_llm.json` | Stage 5's discard pile (only written with `--keep-rejected`) → inspection only |

`confident_llm.json` is intentionally **not** auto-merged into `labeled.json` — decide
your own confidence cutoff and merge deliberately.

---

## Project Structure

```
scripts/
├── run.py                                     # pipeline orchestrator
├── 00_scrape_mit_ocw.py                       # stage 0: search MIT OCW, download PDFs into 01_raw
├── 01_pdf_to_md.py / 01_pdf_to_md.ipynb       # stage 1a: PDF → Markdown (local / Kaggle vllm)
├── 02_postprocess_md.py                       # stage 1b: fix Marker artifacts
├── 03_download_images.py                      # stage 1c: localise images
├── 04_build_qa_dataset.ipynb                  # stage 2: Markdown → JSON
├── 05_clean_split.py                          # stage 3: clean, deduplicate, split
├── 06_classify_difficulty.py / .ipynb         # stage 4: LLM difficulty classification (CLI / Kaggle)
├── 07_filter_confident.py                     # stage 5: keep only high-confidence LLM labels
├── kernel-metadata.json                       # Kaggle push config (stage 2)
├── kernel-metadata.classify-difficulty.json   # Kaggle push config (stage 4)
├── hooks/                                     # AI activity logging
└── setup/                                     # project setup scripts

lib/
├── qa_ingest.py              # multi-source Markdown parser (exam + GitHub adapters)
└── classify_difficulty.py    # Stage 4's self-consistency Ollama classifier

data/exams/
├── 01_raw/                   # input: PDFs and raw .md files
├── 02_standardized/          # stage 1 output: clean Markdown + images
├── 03_aggregated/            # stage 2 output: dataset_qa_all.json
├── 04_curated/               # stage 3 output: labeled / unlabeled / rejected
├── 05_llm_labeled/           # stage 4 output: labeled_llm.json
└── 06_confident/             # stage 5 output: confident_llm.json
```
