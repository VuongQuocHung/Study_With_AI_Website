# Pipeline Report

- **Updated:** 2026-07-01 19:38:35
- **Dataset:** exams
- **Data root:** /home/wanderer210/Documents/AI/C2-App-164/data/exams

## Stage 1 — Standardize
`01_raw → 02_standardized`

- **Status:** ✅ ok
- **Duration:** 4.7s
- **Folder:** ALL
- **Math-repair LLM:** none

| Metric | Count |
| --- | --- |
| Source PDFs (01_raw) | 31 |
| Standardized .md documents | 31 |
| Downloaded images | 78 |

_Last run: 2026-07-01 11:15:00_

## Stage 2 — Build Q&A dataset
`02_standardized → 03_aggregated`

- **Status:** ✅ ok
- **Duration:** 4987.6s
- **Extraction backend:** openai
- **Model:** gpt-4o-mini
- **Format-confidence threshold:** 0.8

| Metric | Count |
| --- | --- |
| Q&A records (dataset_qa_all.json) | 474 |
|   format-confident | 445 |
|   format-low-confidence | 29 |

_Last run: 2026-07-01 12:38:07_

## Stage 3 — Normalize topics
`03_aggregated → 04_normalized`

- **Status:** ✅ ok
- **Duration:** 263.5s
- **Normalization backend:** openai
- **Model:** gpt-4o-mini
- **Label-confidence threshold:** 0.7

| Metric | Count |
| --- | --- |
| Normalized records (confident) | 240 |
|   low-confidence (review) | 234 |
|   sub_topic-review (taxonomy gaps) | 234 |
|   topic · Operating System | 153 |
|   topic · Algorithms & Data Structures | 50 |
|   topic · Database | 34 |
|   topic · Computer Networks | 3 |

_Last run: 2026-07-01 12:42:31_

## Stage 4 — Clean
`04_normalized → 05_curated`

- **Status:** ✅ ok
- **Duration:** 0.1s
- **Method:** rule-based clean & dedup (no LLM)

| Metric | Count |
| --- | --- |
| Cleaned records (cleaned.json) | 240 |
|   rejected (if --keep-rejected) | —  (not produced) |

_Last run: 2026-07-01 12:42:31_

## Stage 5 — Classify difficulty
`05_curated → 06_llm_labeled`

- **Status:** ✅ ok
- **Duration:** 2946.4s
- **Classification backend:** openai
- **Model:** gpt-4o-mini
- **Difficulty-confidence threshold:** 0.7

| Metric | Count |
| --- | --- |
| Labeled records (labeled_llm.json) | 240 |
|   difficulty-confident | 236 |
|   low-confidence (if kept) | —  (not produced) |
|   difficulty · hard (confident) | 118 |
|   difficulty · medium (confident) | 88 |
|   difficulty · easy (confident) | 30 |

_Last run: 2026-07-01 19:38:35_

## Stage 6 — Filter by confidence (optional re-threshold)
`06_llm_labeled → 07_confident`

- **Status:** ✅ ok
- **Method:** re-threshold of Stage 5 labels (no LLM)
- **Difficulty-confidence threshold:** 0.8

| Metric | Count |
| --- | --- |
| Confident records (confident_llm.json) | 35 |
|   below-cutoff (if kept) | —  (not produced) |

_Last run: 2026-06-30 12:07:55_

