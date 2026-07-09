"""Query Transformer — biến đổi câu hỏi gốc trước khi retrieval.

Cung cấp ba chiến lược transform:
    - decompose: Tách câu hỏi phức tạp → nhiều sub-queries.
    - hyde: Sinh hypothetical answer → embed đoạn văn thay vì câu hỏi.
    - step_back: Tổng quát hóa câu hỏi → retrieve ngữ cảnh rộng hơn.

Sử dụng OpenAI API (openai SDK) để thực hiện transform.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time

from openai import AsyncOpenAI, OpenAI

from src.modules.content.core.config import get_settings

import nltk
nltk.download('punkt', quiet=True)
nltk.download('punkt_tab', quiet=True)
from nltk.tokenize import sent_tokenize

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# OpenAI client — khởi tạo một lần, dùng chung cho cả module
# ---------------------------------------------------------------------------

_settings = get_settings()
_client = OpenAI(api_key=_settings.openai_api_key)
_async_client: AsyncOpenAI | None = None
_async_loop_id: int | None = None
_model = _settings.openai_model

# ---------------------------------------------------------------------------
# System prompts cho từng chiến lược
# ---------------------------------------------------------------------------

_DECOMPOSE_SYSTEM_PROMPT = """\
Bạn là trợ lý phân tích câu hỏi học thuật.

Nhiệm vụ: Đọc câu hỏi của sinh viên, nếu câu hỏi chứa nhiều ý hoặc
nhiều khái niệm khác nhau, hãy tách thành các câu hỏi nhỏ, ĐỘC LẬP,
mỗi câu chỉ hỏi về MỘT ý duy nhất.

## Quy tắc:
1. Nếu câu hỏi đã đủ đơn giản (chỉ hỏi 1 ý), trả về mảng chứa đúng
   câu hỏi gốc.
2. Mỗi sub-query phải tự đứng được (không tham chiếu "nó", "cái trên", ...).
3. Giữ nguyên ngôn ngữ gốc của câu hỏi (tiếng Việt → tiếng Việt,
   tiếng Anh → tiếng Anh).
4. Tối đa 4 sub-queries.

## Định dạng đầu ra:
Chỉ trả về JSON array, KHÔNG kèm text giải thích, KHÔNG markdown.

Ví dụ:
Input: "Cây nhị phân là gì và cách duyệt nó như thế nào?"
Output: ["Cây nhị phân là gì?", "Các cách duyệt cây nhị phân?"]

Input: "Giải thích thuật toán Dijkstra"
Output: ["Giải thích thuật toán Dijkstra"]
"""

_HYDE_SYSTEM_PROMPT = """\
Bạn là giảng viên đại học chuyên ngành Công nghệ Thông tin.

Nhiệm vụ: Đọc câu hỏi của sinh viên, sau đó viết MỘT đoạn văn ngắn
(100–200 từ) trả lời câu hỏi đó một cách chính xác và học thuật.

## Quy tắc:
1. Viết bằng cùng ngôn ngữ với câu hỏi.
2. Đoạn văn phải chứa các thuật ngữ chuyên ngành liên quan.
3. Trả lời trực tiếp, không lặp lại câu hỏi.
4. Không cần hoàn hảo 100% — mục đích là tạo embedding gần với
   các đoạn văn thật trong tài liệu.
5. Chỉ trả về đoạn văn, KHÔNG có tiêu đề, KHÔNG có bullet points.
"""

_STEP_BACK_SYSTEM_PROMPT = """\
Bạn là chuyên gia giáo dục đại học.

Nhiệm vụ: Đọc câu hỏi CỤ THỂ của sinh viên, rồi viết lại thành
một câu hỏi TỔNG QUÁT HƠN để retrieve thêm kiến thức nền tảng.

## Quy tắc:
1. Câu hỏi tổng quát phải rộng hơn nhưng vẫn liên quan đến câu hỏi gốc.
2. Giữ nguyên ngôn ngữ gốc.
3. Chỉ trả về DUY NHẤT câu hỏi tổng quát, KHÔNG giải thích.

Ví dụ:
Input: "Cách xoay AVL tree khi mất cân bằng?"
Output: "Cây tự cân bằng (self-balancing BST) hoạt động như thế nào?"

Input: "Sự khác nhau giữa mutex và semaphore?"
Output: "Các cơ chế đồng bộ hóa trong hệ điều hành là gì?"
"""


# ---------------------------------------------------------------------------
# Hàm gọi OpenAI dùng chung
# ---------------------------------------------------------------------------

def _get_async_client() -> AsyncOpenAI:
    global _async_client, _async_loop_id  # noqa: PLW0603

    loop_id = id(asyncio.get_running_loop())
    if _async_client is None or _async_loop_id != loop_id:
        _async_client = AsyncOpenAI(api_key=_settings.openai_api_key)
        _async_loop_id = loop_id
    return _async_client

# def _call_llm(
#     user_prompt: str,
#     system_prompt: str,
#     temperature: float = 0.3,
#     max_tokens: int = 512,
# ) -> str:
#     """Sync OpenAI transform call cũ. Dùng _call_llm_async()."""


async def _call_llm_async(
    user_prompt: str,
    system_prompt: str,
    temperature: float = 0.3,
    max_tokens: int = 512,
) -> str:
    """Gọi OpenAI API async với system prompt và user prompt cho trước."""
    start = time.perf_counter()
    try:
        response = await _get_async_client().chat.completions.create(
            model=_model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=temperature,
            max_tokens=max_tokens,
        )
        logger.debug(
            "OpenAI async transform call done | latency=%.1fms",
            (time.perf_counter() - start) * 1000.0,
        )
        return response.choices[0].message.content.strip()           #type: ignore
    except Exception as exc:
        logger.error("OpenAI async API call failed | error=%s", exc)
        raise RuntimeError(
            f"OpenAI API call failed trong query transform: {exc}"
        ) from exc


def _parse_decompose_result(raw: str, original_query: str) -> list[str]:
    """Parse response JSON array của bước decompose."""
    cleaned = raw
    if cleaned.startswith("```"):
        lines = cleaned.split("\n")
        cleaned = "\n".join(lines[1:-1])

    try:
        result = json.loads(cleaned)
    except json.JSONDecodeError:
        logger.warning(
            "decompose_query JSON parse failed, returning original | raw=%s",
            raw[:200],
        )
        return [original_query]

    if not isinstance(result, list) or not all(isinstance(q, str) for q in result):
        logger.warning(
            "decompose_query unexpected format, returning original | result=%s",
            result,
        )
        return [original_query]

    result = result[:4]

    if not result:
        return [original_query]

    return result


# ---------------------------------------------------------------------------
# Chiến lược 1: Decompose
# ---------------------------------------------------------------------------

# def decompose_query(query: str) -> list[str]:
#     """Sync decompose cũ. Dùng decompose_query_async()."""


async def decompose_query_async(query: str) -> list[str]:
    """Tách câu hỏi thành sub-query bằng OpenAI async client."""
    # raw = await _call_llm_async(
    #     user_prompt=query,
    #     system_prompt=_DECOMPOSE_SYSTEM_PROMPT,
    #     temperature=0.2,
    # )

    # result = _parse_decompose_result(raw, query)

    result = sent_tokenize(query)
    logger.info(
        "decompose_query_async | original=%s | sub_queries=%d",
        query[:80], len(result),
    )
    return result


# ---------------------------------------------------------------------------
# Chiến lược 2: HyDE (Hypothetical Document Embeddings)
# ---------------------------------------------------------------------------

# def hyde_query(query: str) -> str:
#     """Sync HyDE cũ. Dùng hyde_query_async()."""


async def hyde_query_async(query: str) -> str:
    """Sinh hypothetical answer bằng OpenAI async client."""
    try:
        result = await _call_llm_async(
            user_prompt=query,
            system_prompt=_HYDE_SYSTEM_PROMPT,
            temperature=0.5,
            max_tokens=400,
        )
    except RuntimeError:
        logger.warning(
            "hyde_query_async failed, returning original query | query=%s",
            query[:80],
        )
        return query

    if not result:
        return query

    logger.info(
        "hyde_query_async | query=%s | hypothesis_len=%d",
        query[:80], len(result),
    )
    return result


# ---------------------------------------------------------------------------
# Chiến lược 3: Step-Back
# ---------------------------------------------------------------------------

# def step_back_query(query: str) -> str:
#     """Sync step-back cũ. Dùng step_back_query_async()."""


async def step_back_query_async(query: str) -> str:
    """Sinh câu hỏi tổng quát hơn bằng OpenAI async client."""
    try:
        result = await _call_llm_async(
            user_prompt=query,
            system_prompt=_STEP_BACK_SYSTEM_PROMPT,
            temperature=0.3,
            max_tokens=200,
        )
    except RuntimeError:
        logger.warning(
            "step_back_query_async failed, returning original query | query=%s",
            query[:80],
        )
        return query

    if not result:
        return query

    logger.info(
        "step_back_query_async | original=%s | generalized=%s",
        query[:60], result[:60],
    )
    return result


# ---------------------------------------------------------------------------
# Dispatcher
# ---------------------------------------------------------------------------

_VALID_STRATEGIES = {"decompose", "hyde", "step_back"}


# def transform_query(query: str, strategy: str = "decompose") -> list[str]:
#     """Sync dispatcher cũ. Dùng transform_query_async()."""


async def transform_query_async(query: str, strategy: str = "decompose") -> list[str]:
    """Async dispatcher: chọn chiến lược transform và trả về list câu truy vấn."""
    if strategy not in _VALID_STRATEGIES:
        raise ValueError(
            f"Strategy '{strategy}' không hợp lệ. "
            f"Chọn một trong: {', '.join(sorted(_VALID_STRATEGIES))}"
        )

    logger.info(
        "transform_query_async | strategy=%s | query=%s", strategy, query[:80]
    )

    if strategy == "decompose":
        return await decompose_query_async(query)

    if strategy == "hyde":
        return [await hyde_query_async(query)]

    return [await step_back_query_async(query)]

if __name__ == "__main__":
    import asyncio

    print(asyncio.run(transform_query_async(query = """Cây nhị phân là gì     Mảng 1 chiều là gì   so sánh cây nhị phân và mảng 1 chiều cho tôi""")))
