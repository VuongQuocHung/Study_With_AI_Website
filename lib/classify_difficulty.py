"""
classify_difficulty.py — dedicated downstream classifier for `difficulty`.

qa_ingest.py (Stage A) and enrich.py (Stage B) both leave `difficulty` / `label_source`
as None for records the source didn't grade (see enrich.py's docstring: "left null so
a dedicated downstream classifier can fill it"). This module is that classifier.

The model emits a *calibrated probability distribution* over the three levels
(easy / medium / hard) for each question, plus the argmax label. We don't trust a single
greedy sample's verbalized numbers, so when k > 1 we draw k samples at temperature > 0 and
average the per-sample distributions (Monte-Carlo probability averaging) for a steadier,
better-calibrated estimate. `highest_probability` (the winning level's mass) doubles as
`difficulty_confidence` so the downstream confidence filter (08_filter_confident.py) keeps
working unchanged — filter on it to keep only the records the model was sure about.
"""
import json
import re

DIFFICULTIES = ("easy", "medium", "hard")

_SYS = (
    "You classify the difficulty of one exam/interview question for a graduate-level "
    "deep learning / ML course into exactly one level: easy, medium, or hard, and you "
    "output CALIBRATED probabilities for all three levels.\n"
    "\n"
    "Rubric — judge the COGNITIVE DEMAND of solving the question:\n"
    "- easy: pure theory or recall — definitions, concept explanation, true/false, "
    "multiple-choice, fact identification. No multi-step reasoning.\n"
    "- medium: single-step or simple calculation/application; straightforward use of one "
    "formula or one concept.\n"
    "- hard: multi-step calculation, derivation, proof, or reasoning that chains several "
    "concepts together.\n"
    "Do NOT infer difficulty from how many points it is worth or how many sub-questions it "
    "has — a long, multi-part question can still be easy.\n"
    "\n"
    "Instructions:\n"
    "- Base the decision on the reasoning required, not the surface format alone.\n"
    "- Probabilities for easy, medium, hard MUST sum to 1.0, rounded to 2 decimals.\n"
    "- Reflect genuine uncertainty: if torn between two levels, split the mass (e.g. "
    "0.5/0.5) instead of forcing 1.0. Confident cases may approach 0.9+.\n"
    "- label = the level with the highest probability.\n"
    "- highest_probability = that maximum value.\n"
    "- Return ONLY valid JSON, no markdown, no preamble, no trailing text:\n"
    '  {"easy": <float>, "medium": <float>, "hard": <float>, '
    '"label": "easy"|"medium"|"hard", "highest_probability": <float>}\n'
    "You may think privately first, but the LAST thing in your response must be that JSON "
    "object and nothing else."
)


def build_prompt(question: str, answer: str) -> list:
    user = f"QUESTION:\n{question}\n\nANSWER:\n{answer}\n\nReturn the JSON now."
    return [{"role": "system", "content": _SYS},
            {"role": "user", "content": user}]


def extract_json(text: str) -> dict:
    """Pull the trailing JSON object out of a completion.

    Strips DeepSeek-R1-style <think>...</think> reasoning blocks first — forcing
    grammar-constrained decoding over the whole completion would clip that reasoning,
    so we let the model think freely and just parse what's left.
    """
    if not text:
        raise ValueError("empty completion")
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S)
    text = re.sub(r"```(?:json)?", "", text).strip()
    start = text.rfind("{")
    if start == -1:
        raise ValueError("no JSON object in completion")
    depth = 0
    for i in range(start, len(text)):
        depth += (text[i] == "{") - (text[i] == "}")
        if depth == 0:
            return json.loads(text[start:i + 1])
    raise ValueError("unterminated JSON object")


def _parse_probs(obj: dict) -> dict | None:
    """Read easy/medium/hard out of one model reply and renormalize to sum 1.

    Lenient on the model's arithmetic (a reply that sums to 0.99 or 1.02 is fine — we
    rescale), strict on structure: a missing key, a non-number, a negative, or an
    all-zero distribution makes the whole sample unusable (returns None) so it doesn't
    pollute the average.
    """
    if not isinstance(obj, dict):
        return None
    try:
        vals = {d: float(obj[d]) for d in DIFFICULTIES}
    except (KeyError, TypeError, ValueError):
        return None
    if any(v < 0 for v in vals.values()):
        return None
    total = sum(vals.values())
    if total <= 0:
        return None
    return {d: vals[d] / total for d in DIFFICULTIES}


def _round_probs(probs: dict) -> dict:
    """Round to 2 decimals while guaranteeing the three still sum to exactly 1.00.

    Naive per-key rounding can drift (0.333*3 -> 0.99); we dump the residual onto the
    highest-mass level so the published numbers always add up.
    """
    rounded = {d: round(probs[d], 2) for d in DIFFICULTIES}
    residual = round(1.0 - sum(rounded.values()), 2)
    if residual:
        top = max(DIFFICULTIES, key=lambda d: probs[d])
        rounded[top] = round(rounded[top] + residual, 2)
    return rounded


# --------------------------------------------------------------- llm backend ==
def llm_complete(messages, backend="openai", model="gpt-4o-mini",
                  host="http://localhost:11434", temperature=0.7, timeout=120,
                  max_tokens=512, api_key=None, base_url=None, **kw) -> str:
    """Return raw model text for one sample.

    backend='openai' (default): OpenAI-compatible /chat/completions endpoint, key/base
        from OPENAI_API_KEY / OPENAI_BASE_URL (or passed explicitly). No GPU.
    backend='ollama': plain HTTP call to a local `ollama serve` (host=).
    backend='mock': deterministic stand-in, no server required — for dev/testing.
    """
    if backend == "openai":
        return _openai_complete(messages, model=model, temperature=temperature,
                                max_tokens=max_tokens, timeout=timeout,
                                api_key=api_key, base_url=base_url)
    if backend == "ollama":
        import requests
        resp = requests.post(
            f"{host}/api/chat",
            json={
                "model": model,
                "messages": messages,
                "stream": False,
                "options": {"temperature": temperature},
            },
            timeout=timeout,
        )
        resp.raise_for_status()
        return resp.json()["message"]["content"]
    if backend == "mock":
        return _mock_complete(messages)
    raise NotImplementedError(f"backend={backend!r} not wired")


def _openai_complete(messages, model, temperature, max_tokens, timeout,
                     api_key=None, base_url=None) -> str:
    """Delegate to qa_ingest._openai_chat so the OpenAI param-probe (reasoning models
    drop temperature / rename max_tokens) and usage tally live in one place rather than
    being duplicated here. qa_ingest is a sibling in lib/ with only stdlib imports at
    module load, so importing it is cheap and side-effect free."""
    import os
    import sys
    lib_dir = os.path.dirname(os.path.abspath(__file__))
    if lib_dir not in sys.path:
        sys.path.insert(0, lib_dir)
    import qa_ingest
    return qa_ingest._openai_chat(messages, model=model, temperature=temperature,
                                  max_tokens=max_tokens, timeout=timeout,
                                  api_key=api_key, base_url=base_url)


def _mock_complete(messages) -> str:
    text = messages[-1]["content"].lower()
    if len(text) < 300:
        probs = {"easy": 0.8, "medium": 0.15, "hard": 0.05}
    elif len(text) > 1200:
        probs = {"easy": 0.05, "medium": 0.2, "hard": 0.75}
    else:
        probs = {"easy": 0.2, "medium": 0.6, "hard": 0.2}
    label = max(DIFFICULTIES, key=lambda d: probs[d])
    return json.dumps({**probs, "label": label, "highest_probability": probs[label]})


# ------------------------------------------------------- probability ensemble ==
def classify_difficulty(question: str, answer: str, k: int = 5, backend="openai",
                         model="gpt-4o-mini", temperature=0.7, **kw) -> dict:
    """Sample k times and average the per-sample probability distributions.

    Unparseable/failed samples are dropped from the average (rather than ignored
    silently): if EVERY sample fails we surface why, so a misconfiguration like a wrong
    model name doesn't masquerade as a confident None. `label` is the argmax of the
    averaged distribution and `highest_probability` its mass (mirrored into
    `difficulty`/`difficulty_confidence` for downstream compatibility).
    """
    messages = build_prompt(question, answer)
    acc = {d: 0.0 for d in DIFFICULTIES}
    n = 0
    last_error = None

    for _ in range(max(k, 1)):
        try:
            raw = llm_complete(messages, backend=backend, model=model,
                                temperature=temperature, **kw)
            probs = _parse_probs(extract_json(raw))
            if probs:
                for d in DIFFICULTIES:
                    acc[d] += probs[d]
                n += 1
        except Exception as e:
            last_error = e

    if n == 0:
        return {
            "difficulty": None,
            "label": None,
            "label_source": None,
            "difficulty_confidence": 0.0,
            "highest_probability": 0.0,
            "difficulty_probs": {d: 0.0 for d in DIFFICULTIES},
            "_classify_failed": True,
            "_error": str(last_error) if last_error else "no usable distributions in replies",
        }

    mean = {d: acc[d] / n for d in DIFFICULTIES}
    probs = _round_probs(mean)
    label = max(DIFFICULTIES, key=lambda d: probs[d])
    highest = probs[label]
    return {
        "difficulty": label,            # canonical field used by Stages 5 & 6
        "label": label,                 # spec's name for the same value
        "label_source": "llm",
        "difficulty_confidence": highest,   # 08_filter_confident.py filters on this
        "highest_probability": highest,
        "difficulty_probs": probs,
    }


def split_by_confidence(records, min_confidence=0.8):
    """Split classified records on `difficulty_confidence` at the cutoff.

    Returns (confident, low_confidence). A record with no confidence or a failed
    classification (difficulty_confidence None) counts as low-confidence. Shared by
    Stage 5 (folds the filter into the classify run) and Stage 6 (08_filter_confident,
    for re-thresholding) so the two never drift apart."""
    confident, low = [], []
    for r in records:
        c = r.get("difficulty_confidence")
        (confident if (c is not None and c >= min_confidence) else low).append(r)
    return confident, low


def classify_records(records, k=5, backend="openai", model="gpt-4o-mini",
                      temperature=0.7, progress=None, **kw):
    """Classify a list of Stage-A/B records in place (returns new dicts; never mutates input).

    `progress`, if given, is called as progress(i, total) after each record — wire it to
    tqdm or a print statement from the caller, this module stays notebook-agnostic.
    """
    out = []
    total = len(records)
    for i, rec in enumerate(records):
        result = classify_difficulty(
            rec.get("question", ""), rec.get("answer", ""),
            k=k, backend=backend, model=model, temperature=temperature, **kw,
        )
        merged = dict(rec)
        merged.update(result)
        out.append(merged)
        if progress:
            progress(i + 1, total)
    return out
