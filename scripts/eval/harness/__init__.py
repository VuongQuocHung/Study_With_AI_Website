"""RAG evaluation harness (Steps 4–7).

A small, dependency-light package that scores the "Review & Revise" RAG
assistant against the frozen gold/silver datasets:

    Step 4  retrieval_eval   — Hit@k / Recall@k / Precision@k / MRR / MAP / nDCG
    Step 5  generation_eval  — Answer Correctness, Faithfulness, Relevancy, Citations
    Step 6  safety_eval      — prompt-injection block / OOS refusal / abstention
    Step 7  cost_latency     — TTFT, total latency, token cost per interaction

Design goals:
    * Reuse the REAL production components wherever they import with only an
      OpenAI key (BM25 index, InputGuard, GenerationPipeline, citation validator).
    * Degrade gracefully: Step 4 runs fully offline; Steps 5–7 need OPENAI_API_KEY.
    * Never invent numbers — every metric is computed from a real prediction.

See `scripts/eval/README.md` and `README_evaluation.md` (§3 Workflow).
"""
