# Deep Learning Q&A Dataset

A curated dataset of **282 question-answer pairs** covering deep learning topics, built from Stanford CS230 exam papers and GitHub interview question repositories.

---

## Dataset at a Glance

| | Count |
|---|---|
| Total Q&A pairs | 282 |
| With answers | 268 |
| With images | 26 |
| Labeled (difficulty known) | 238 |
| Unlabeled (needs classification) | 30 |
| Rejected (no usable question/answer) | 14 |

**Difficulty distribution (labeled set):**

| Easy | Medium | Hard |
|------|--------|------|
| 41   | 150    | 47   |

---

## Sources

| Source | Type | Records |
|--------|------|---------|
| Stanford CS230 — Fall 2018 exam | `stanford_exam` | 54 |
| Stanford CS230 — Winter 2019 exam | `stanford_exam` | 52 |
| Stanford CS230 — Fall 2019 exam | `stanford_exam` | 37 |
| Stanford CS230 — Winter 2020 exam | `stanford_exam` | 38 |
| Stanford CS230 — Fall 2020 exam | `stanford_exam` | 33 |
| Stanford CS230 — Winter 2021 exam | `stanford_exam` | 24 |
| [youssefHosni/Data-Science-Interview-Questions-Answers](https://github.com/youssefHosni/Data-Science-Interview-Questions-Answers) | `github` | 44 |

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
  ],
  "has_answer": true,
  "source_type": "stanford_exam"
}
```

**Field notes:**
- `difficulty` — `"Easy"` / `"Medium"` / `"Hard"` for exam records; `null` for GitHub records (unlabeled)
- `images[].role` — `"question"` | `"answer"` | `"context"`
- `images[].kind` — `"local"` (downloaded, relative path) | `"url"` (remote)
- `label_source` — `"gold"` for human-labeled records, `null` for records needing classification

---

## Pipeline

Raw PDF and Markdown sources are processed through three stages:

```
data/01_raw/          →  data/02_standardized/  →  data/03_aggregated/  →  data/04_curated/
  PDFs + .md              clean Markdown              dataset_qa_all.json     labeled.json
                          + local images                                      unlabeled.json
                                                                              rejected.json
```

| Stage | Script | What it does |
|-------|--------|--------------|
| 1a | `scripts/01_pdf_to_md.py` | Convert PDFs → Markdown via Marker (with optional LLM math repair); move stray `.md` files |
| 1b | `scripts/02_postprocess_md.py` | Fix Marker artifacts: code block fences, inline math, table formatting |
| 1c | `scripts/03_download_images.py` | Download remote images and rewrite links to local paths |
| 2  | `scripts/04_build_qa_dataset.ipynb` | Parse all Markdown files → unified JSON schema (auto-detects exam vs GitHub format) |
| 3  | `scripts/05_clean_split.py` | Clean records, deduplicate, split into labeled / unlabeled / rejected |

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

### Run the full pipeline

```bash
# Interactive — prompts you to pick stage(s) and folder
python scripts/run.py

# Run all stages, specific folder
python scripts/run.py --stages all --folder deep_learning

# Run only stages 2 and 3 (skip PDF conversion)
python scripts/run.py --stages 2 3

# Stage 1 options
python scripts/run.py --stages 1 --folder deep_learning --llm gemini --force
```

**Common flags:**

| Flag | Applies to | Description |
|------|-----------|-------------|
| `--stages 1 2 3` or `all` | — | Which stages to run (skips interactive menu) |
| `--folder NAME` | Stage 1 | Process one subfolder of `data/01_raw` |
| `--all` | Stage 1 | Process all subfolders |
| `--force` | Stage 1 & 3 | Re-do existing outputs |
| `--llm gemini\|ollama\|none` | Stage 1 | LLM backend for math repair |
| `--no-images` | Stage 1 | Skip remote image download |
| `--no-zip` | Stage 1 | Skip intermediate zip |
| `--keep-rejected` | Stage 3 | Also write `rejected.json` |

### Run on Kaggle

The notebook `scripts/04_build_qa_dataset.ipynb` is Kaggle-ready. Push with:

```bash
kaggle kernels push -p scripts/
```

Kernel config is in `scripts/kernel-metadata.json`. The notebook auto-detects the environment (`IS_KAGGLE`) and adjusts paths accordingly.

---

## Output Files

| File | Description |
|------|-------------|
| `data/02_standardized/deep_learning/*.md` | Clean Markdown, one file per source |
| `data/02_standardized/deep_learning/*_images/` | Downloaded figures |
| `data/03_aggregated/dataset_qa_all.json` | All 282 records, unified schema |
| `data/04_curated/labeled.json` | 238 records with gold difficulty labels → fine-tuning |
| `data/04_curated/unlabeled.json` | 30 records without labels → needs LLM classifier |
| `data/04_curated/rejected.json` | 14 records too broken to use → inspection only |

---

## Project Structure

```
scripts/
├── run.py                       # pipeline orchestrator
├── 01_pdf_to_md.py              # stage 1a: PDF → Markdown
├── 02_postprocess_md.py         # stage 1b: fix Marker artifacts
├── 03_download_images.py        # stage 1c: localise images
├── 04_build_qa_dataset.ipynb    # stage 2: Markdown → JSON
├── 05_clean_split.py            # stage 3: clean, deduplicate, split
├── kernel-metadata.json         # Kaggle push config
├── hooks/                       # AI activity logging
└── setup/                       # project setup scripts

lib/
├── qa_ingest.py                 # multi-source Markdown parser (exam + GitHub adapters)
└── enrich.py                    # enrichment helpers

data/
├── 01_raw/                      # input: PDFs and raw .md files
├── 02_standardized/             # stage 1 output: clean Markdown + images
├── 03_aggregated/               # stage 2 output: dataset_qa_all.json
└── 04_curated/                  # stage 3 output: labeled / unlabeled / rejected
```
