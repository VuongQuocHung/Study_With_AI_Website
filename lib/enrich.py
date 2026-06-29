"""
enrich.py — source-AGNOSTIC semantic enrichment into the final dataset schema.

Stage A (qa_ingest.py): turn each .md into clean {question, answer, images, source}
                        pairs. Structure varies by source; this part stays generic.
Stage B (this module):  one universal LLM pass classifies each pair into the final
                        schema. It works on the Q/A *text*, so it is identical for
                        every source you will ever crawl — no per-source code.

The LLM ONLY classifies. It never rewrites `question` or `answer` (those are passed
through verbatim from extraction), so answers/LaTeX/figures keep full fidelity.

Final record schema:
{
  "id": "...", "source": {"title","repo","url"},
  "domain","topic","subtopic","difficulty",
  "tags": [...], "question_type": "...",
  "question": "...", "answer": "...", "images": [...],
  "requires_figure": false, "keywords": [...]
}

`requires_figure` is structural (from Stage A, not the LLM): it flags pairs whose
question depends on an image/figure, i.e. the ones a text-only model or text-only
training run will silently get wrong. Cheap to keep; filter on it downstream.
"""
import json, re

# --------------------------------------------------------- controlled vocab ==
# Closed enums (model is forced into these). Open-but-seeded for domain.
QUESTION_TYPES = {
    "conceptual", "mathematical", "coding", "applied",
    "definition", "proof", "multiple_choice", "true_false", "short_answer",
}
DIFFICULTIES = {"easy", "medium", "hard"}
DOMAIN_SEED = [
    "Deep Learning", "Machine Learning", "Statistics", "Probability",
    "Computer Vision", "Natural Language Processing", "Reinforcement Learning",
    "Optimization", "Linear Algebra", "Mathematics", "Programming",
    "Data Structures", "Systems",
]
# light synonym map so the model's casing/abbreviations don't fragment the dataset
_DOMAIN_SYNONYMS = {
    "dl": "Deep Learning", "deep learning": "Deep Learning",
    "ml": "Machine Learning", "machine learning": "Machine Learning",
    "nlp": "Natural Language Processing", "cv": "Computer Vision",
    "rl": "Reinforcement Learning", "math": "Mathematics",
    "stats": "Statistics", "statistics": "Statistics",
}

# ------------------------------------------------------------- json helpers ==
def extract_json(text: str) -> dict:
    """Pull the first JSON object out of an LLM reply (tolerates ``` fences/prose)."""
    if not text:
        raise ValueError("empty completion")
    text = re.sub(r"```(?:json)?", "", text).strip()
    start = text.find("{")
    if start == -1:
        raise ValueError("no JSON object in completion")
    depth = 0
    for i in range(start, len(text)):
        depth += (text[i] == "{") - (text[i] == "}")
        if depth == 0:
            return json.loads(text[start:i + 1])
    raise ValueError("unterminated JSON object")

def _norm_tag(s: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", str(s).lower()).strip("-")
    return s

def _norm_domain(s):
    if not s:
        return None
    key = str(s).strip().lower()
    if key in _DOMAIN_SYNONYMS:
        return _DOMAIN_SYNONYMS[key]
    for d in DOMAIN_SEED:                       # case-insensitive match to seed
        if d.lower() == key:
            return d
    return str(s).strip()                       # novel domain kept verbatim (flagged later)

def _clean_list(xs, n):
    out, seen = [], set()
    for x in xs or []:
        t = _norm_tag(x)
        if t and t not in seen:
            seen.add(t); out.append(t)
    return out[:n]

# --------------------------------------------------------------- validation ==
def validate_enrichment(d: dict) -> dict:
    """Coerce a raw model dict into safe, normalized enrichment fields.
    NOTE: difficulty is intentionally NOT handled here — it is preserved from
    Stage A (gold) or left null for a dedicated downstream classifier."""
    qt = str(d.get("question_type", "")).strip().lower().replace(" ", "_")
    if qt not in QUESTION_TYPES:
        qt = "conceptual"
    return {
        "domain":   _norm_domain(d.get("domain")) or "Machine Learning",
        "topic":    (str(d.get("topic")).strip() if d.get("topic") else None),
        "subtopic": (str(d.get("subtopic")).strip() if d.get("subtopic") else None),
        "question_type": qt,
        "tags":     _clean_list(d.get("tags"), 8),
        "keywords": _clean_list(d.get("keywords"), 12),
        "_novel_domain": _norm_domain(d.get("domain")) not in DOMAIN_SEED
                         if d.get("domain") else False,
    }

# ------------------------------------------------------------------- prompt ==
_SYS = (
    "You are a dataset labeler for exam/interview Q&A in technical subjects. "
    "Given a QUESTION and its ANSWER, output ONLY a JSON object classifying the "
    "pair. Do NOT rewrite, summarize, or repeat the question or answer text.\n"
    "Do NOT assign difficulty — that is handled separately and must not be guessed here.\n"
    f"- question_type: exactly one of {sorted(QUESTION_TYPES)}\n"
    f"- domain: prefer one of {DOMAIN_SEED} (else the best concise label)\n"
    "- topic: a broad area within the domain (e.g. 'Neural Networks')\n"
    "- subtopic: the specific concept (e.g. 'Autoencoders'), or null\n"
    "- tags: 3-6 short kebab-case concept tags\n"
    "- keywords: salient terms appearing in the Q/A, kebab-case\n"
    "Return JSON with exactly these keys: domain, topic, subtopic, "
    "question_type, tags, keywords."
)

def build_prompt(question: str, answer: str) -> list:
    user = f"QUESTION:\n{question}\n\nANSWER:\n{answer}\n\nReturn the JSON now."
    return [{"role": "system", "content": _SYS},
            {"role": "user", "content": user}]

# JSON schema for vLLM guided decoding (eliminates parse failures entirely)
ENRICH_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "domain": {"type": "string"},
        "topic": {"type": ["string", "null"]},
        "subtopic": {"type": ["string", "null"]},
        "question_type": {"type": "string", "enum": sorted(QUESTION_TYPES)},
        "tags": {"type": "array", "items": {"type": "string"}},
        "keywords": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["domain", "topic", "subtopic",
                 "question_type", "tags", "keywords"],
}

# --------------------------------------------------------------- llm backend ==
def llm_complete(messages, backend="mock", **kw) -> str:
    """Return raw model text. Swap the backend for real Qwen on your 2xT4.

    backend='vllm'  (recommended): start once, reuse; guided JSON = no parse retries
        from vllm import LLM, SamplingParams
        from vllm.sampling_params import GuidedDecodingParams
        _LLM = LLM(model="Qwen/Qwen2.5-7B-Instruct", tensor_parallel_size=2,
                   dtype="float16", max_model_len=4096)         # 2xT4, fp16
        gd = GuidedDecodingParams(json=ENRICH_JSON_SCHEMA)
        sp = SamplingParams(temperature=0.0, max_tokens=400, guided_decoding=gd)
        prompt = _LLM.get_tokenizer().apply_chat_template(
                    messages, tokenize=False, add_generation_prompt=True)
        return _LLM.generate(prompt, sp)[0].outputs[0].text

    backend='transformers' (no vLLM): model.generate with the chat template,
        temperature=0; then extract_json() handles fences/prose.
    """
    if backend == "mock":
        return _mock_complete(messages)
    raise NotImplementedError(f"wire backend={backend!r} (see docstring)")

def _mock_complete(messages) -> str:
    """Deterministic keyword stand-in so the pipeline is testable without a GPU.
    Replace with a real model in production — this is NOT a classifier."""
    text = messages[-1]["content"].lower()
    has = lambda *ws: any(w in text for w in ws)
    domain = "Deep Learning" if has("neural", "gradient", "cnn", "rnn", "lstm",
                                    "activation", "dropout", "batch norm") else "Machine Learning"
    subtopic = next((s for k, s in [
        ("autoencoder", "Autoencoders"), ("activation", "Activation Functions"),
        ("batch norm", "Batch Normalization"), ("convolutional", "CNNs"),
        ("vanishing gradient", "Vanishing Gradients"), ("lstm", "LSTMs"),
        ("transfer learning", "Transfer Learning"), ("regulariz", "Regularization"),
    ] if k in text), None)
    qt = ("mathematical" if has("formula", "derivative", "compute", "$$", "\\frac")
          else "multiple_choice" if has("circle", "(i)", "(ii)") else "conceptual")
    diff = "easy" if len(text) < 300 else "hard" if len(text) > 1200 else "medium"
    tags = [w for w in ["autoencoder", "representation-learning", "unsupervised-learning",
                        "activation-function", "batch-normalization", "overfitting",
                        "gradient", "cnn", "lstm"] if w.replace("-", " ") in text][:6]
    return json.dumps({
        "domain": domain, "topic": "Neural Networks", "subtopic": subtopic,
        "difficulty": diff, "question_type": qt,
        "tags": tags or ["deep-learning"], "keywords": tags[:4] or ["neural-network"],
    })

# ---------------------------------------------------------- assemble record ==
def _flatten_source(rec: dict) -> dict:
    so = rec.get("source_origin", {}) or {}
    title = so.get("title") or so.get("display") or so.get("course")
    return {"title": title, "repo": so.get("repo"), "url": so.get("url")}

_GOLD_DIFFICULTIES = {"Easy", "Medium", "Hard"}

def enrich_pair(rec: dict, backend="mock", retries=2) -> dict:
    """Take one Stage-A record -> final-schema record.

    Difficulty is NOT generated here. It is preserved from Stage A when the
    source provided one (gold), otherwise left null so a dedicated downstream
    classifier can fill it (and stamp its own provenance)."""
    q, a = rec.get("question", ""), rec.get("answer", "")
    raw = ""
    for _ in range(retries + 1):
        try:
            raw = llm_complete(build_prompt(q, a), backend=backend)
            enr = validate_enrichment(extract_json(raw))
            break
        except Exception:
            enr = None
    if enr is None:                                  # never drop a pair on LLM failure
        enr = validate_enrichment({})                # safe defaults; flag for review
        enr["_enrich_failed"] = True

    # --- difficulty: gold-or-null, never model-guessed at this stage ---------
    gold = rec.get("difficulty")
    gold = gold if gold in _GOLD_DIFFICULTIES else None

    return {
        "id": rec.get("uid") or rec.get("id"),
        "source": _flatten_source(rec),
        "domain": enr["domain"],
        "topic": enr["topic"],
        "subtopic": enr["subtopic"],
        "difficulty": gold,                          # preserved from source, or None
        "label_source": "gold" if gold else None,    # downstream classifier sets "llm"
        "tags": enr["tags"],
        "question_type": enr["question_type"],
        "question": q,                               # verbatim, never model-touched
        "answer": a,                                 # verbatim, never model-touched
        "images": rec.get("images", []),
        "requires_figure": bool(rec.get("requires_figure", False)),
        "keywords": enr["keywords"],
    }

def enrich_records(records, backend="mock"):
    return [enrich_pair(r, backend=backend) for r in records]
