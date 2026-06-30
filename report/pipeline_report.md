# Pipeline Report

- **Updated:** 2026-06-30 12:07:55
- **Dataset:** exams
- **Data root:** /home/wanderer210/Documents/AI/C2-App-164/data/exams

## Stage 1 — Standardize
`01_raw → 02_standardized`

- **Folder:** ALL
- **Math-repair LLM:** none

| Metric | Count |
| --- | --- |
| Source PDFs (01_raw) | 31 |
| Standardized .md documents | 31 |
| Downloaded images | 78 |

_Last run: 2026-06-30 12:07:55_

## Stage 2 — Build Q&A dataset
`02_standardized → 03_aggregated`

- **Extraction backend:** openai
- **Model:** gpt-4o-mini
- **Format-confidence threshold:** 0.8

| Metric | Count |
| --- | --- |
| Q&A records (dataset_qa_all.json) | 481 |
|   format-confident | 449 |
|   format-low-confidence | 32 |

_Last run: 2026-06-30 12:07:55_

## Stage 3 — Normalize topics
`03_aggregated → 04_normalized`

- **Normalization backend:** openai
- **Model:** gpt-4o-mini
- **Label-confidence threshold:** 0.8

| Metric | Count |
| --- | --- |
| Normalized records (confident) | 171 |
|   low-confidence (review) | 310 |
|   topic · Operating System | 83 |
|   topic · Algorithms & Data Structures | 48 |
|   topic · Database | 24 |
|   topic · Computer Networks | 16 |

_Last run: 2026-06-30 12:07:55_

## Stage 4 — Clean
`04_normalized → 05_curated`

- **Method:** rule-based clean & dedup (no LLM)

| Metric | Count |
| --- | --- |
| Cleaned records (cleaned.json) | 171 |
|   rejected (if --keep-rejected) | —  (not produced) |

_Last run: 2026-06-30 12:07:55_

## Stage 5 — Classify difficulty
`05_curated → 06_llm_labeled`

- **Classification backend:** openai
- **Model:** gpt-4o-mini
- **Difficulty-confidence threshold:** 0.8

| Metric | Count |
| --- | --- |
| Labeled records (labeled_llm.json) | 171 |
|   difficulty-confident | 35 |
|   low-confidence (if kept) | —  (not produced) |
|   difficulty · easy (confident) | 28 |
|   difficulty · hard (confident) | 6 |
|   difficulty · medium (confident) | 1 |

_Last run: 2026-06-30 12:07:55_

## Stage 6 — Filter by confidence (optional re-threshold)
`06_llm_labeled → 07_confident`

- **Method:** re-threshold of Stage 5 labels (no LLM)
- **Difficulty-confidence threshold:** 0.8

| Metric | Count |
| --- | --- |
| Confident records (confident_llm.json) | 35 |
|   below-cutoff (if kept) | —  (not produced) |

_Last run: 2026-06-30 12:07:55_

