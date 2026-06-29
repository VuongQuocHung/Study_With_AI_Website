"""
classify_difficulty.py — dedicated downstream classifier for `difficulty`.

qa_ingest.py (Stage A) and enrich.py (Stage B) both leave `difficulty` / `label_source`
as None for records the source didn't grade (see enrich.py's docstring: "left null so
a dedicated downstream classifier can fill it"). This module is that classifier.

Confidence comes from self-consistency, not a verbalized score: a model asked to output
"confidence: 0.9" is notoriously uncalibrated. Instead we sample the same prompt k times
at temperature > 0 and use the majority-vote share as the confidence — a cheap, well
established trick for a 3-way categorical label. Filter on `difficulty_confidence` to
keep only the records the model was consistently sure about.
"""
import json
import re
from collections import Counter

DIFFICULTIES = ("Easy", "Medium", "Hard")

_SYS = (
    "You are grading the difficulty of an exam/interview question for a graduate-level "
    "deep learning / ML course. Read the QUESTION and ANSWER, then respond with ONLY a "
    'JSON object: {"difficulty": "Easy"|"Medium"|"Hard"}.\n'
    "- Easy: recall of a definition or a single well-known fact.\n"
    "- Medium: requires applying a concept, comparing two or more ideas, or a short derivation.\n"
    "- Hard: multi-step reasoning, a non-trivial derivation, or combining several concepts.\n"
    "Think privately if you need to, but the LAST thing in your response must be the JSON "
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


def _normalize(value) -> str | None:
    key = str(value).strip().capitalize()
    return key if key in DIFFICULTIES else None


# --------------------------------------------------------------- llm backend ==
def llm_complete(messages, backend="ollama", model="deepseek-r1:14b",
                  host="http://localhost:11434", temperature=0.7, timeout=120, **kw) -> str:
    """Return raw model text for one sample.

    backend='ollama' (default): plain HTTP call to a local `ollama serve`.
    backend='mock': deterministic stand-in, no GPU/server required — for dev/testing.
    """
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


def _mock_complete(messages) -> str:
    text = messages[-1]["content"].lower()
    diff = "Easy" if len(text) < 300 else "Hard" if len(text) > 1200 else "Medium"
    return json.dumps({"difficulty": diff})


# ------------------------------------------------------- self-consistency ==
def classify_difficulty(question: str, answer: str, k: int = 5, backend="ollama",
                         model="deepseek-r1:14b", temperature=0.7, **kw) -> dict:
    """Sample k times and vote. Returns difficulty + a vote-share confidence (out of k,
    so unparseable samples count against confidence rather than being ignored)."""
    messages = build_prompt(question, answer)
    votes = Counter()
    last_error = None

    for _ in range(max(k, 1)):
        try:
            raw = llm_complete(messages, backend=backend, model=model,
                                temperature=temperature, **kw)
            label = _normalize(extract_json(raw).get("difficulty"))
            if label:
                votes[label] += 1
        except Exception as e:
            last_error = e  # an unparseable/failed sample just doesn't get a vote,
                             # but if EVERY sample fails we surface why below instead
                             # of silently returning a bare None (e.g. wrong model name).

    if not votes:
        return {
            "difficulty": None,
            "label_source": None,
            "label_model": None,
            "difficulty_confidence": 0.0,
            "difficulty_votes": {d: 0.0 for d in DIFFICULTIES},
            "_classify_failed": True,
            "_error": str(last_error) if last_error else "no votes (unparseable replies)",
        }

    best, best_count = votes.most_common(1)[0]
    return {
        "difficulty": best,
        "label_source": "llm",
        "label_model": model,
        "difficulty_confidence": round(best_count / k, 3),
        "difficulty_votes": {d: round(votes.get(d, 0) / k, 3) for d in DIFFICULTIES},
    }


def classify_records(records, k=5, backend="ollama", model="deepseek-r1:14b",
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
