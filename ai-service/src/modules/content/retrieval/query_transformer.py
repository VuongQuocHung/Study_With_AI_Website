"""Query Transformer — biến đổi câu hỏi gốc trước khi retrieval.

Cung cấp ba chiến lược transform:
    - decompose: Tách câu hỏi phức tạp → nhiều sub-queries.
    - hyde: Sinh hypothetical answer → embed đoạn văn thay vì câu hỏi.
    - step_back: Tổng quát hóa câu hỏi → retrieve ngữ cảnh rộng hơn.

Sử dụng OpenAI API (openai SDK) để thực hiện transform.
"""

from __future__ import annotations

import json
import logging

from openai import OpenAI

from src.modules.content.core.config import get_settings

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# OpenAI client — khởi tạo một lần, dùng chung cho cả module
# ---------------------------------------------------------------------------

_settings = get_settings()
_client = OpenAI(api_key=_settings.openai_api_key)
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

def _call_llm(
    user_prompt: str,
    system_prompt: str,
    temperature: float = 0.3,
    max_tokens: int = 512,
) -> str:
    """Gọi OpenAI API với system prompt và user prompt cho trước.

    Args:
        user_prompt: Nội dung user prompt.
        system_prompt: System instruction.
        temperature: Độ ngẫu nhiên. Thấp = nhất quán hơn.
        max_tokens: Số token tối đa cho response.

    Returns:
        Chuỗi text response đã strip.

    Raises:
        RuntimeError: Nếu API call thất bại.
    """
    try:
        response = _client.chat.completions.create(
            model=_model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=temperature,
            max_tokens=max_tokens,
        )
        return response.choices[0].message.content.strip()           #type: ignore
    except Exception as exc:
        logger.error("OpenAI API call failed | error=%s", exc)
        raise RuntimeError(
            f"OpenAI API call failed trong query transform: {exc}"
        ) from exc


# ---------------------------------------------------------------------------
# Chiến lược 1: Decompose
# ---------------------------------------------------------------------------

def decompose_query(query: str) -> list[str]:
    """Tách một câu hỏi phức tạp thành nhiều câu hỏi nhỏ hơn bằng OpenAI.

    VD: "Cây nhị phân là gì và cách duyệt nó như thế nào?"
    → ["Cây nhị phân là gì?", "Các cách duyệt cây nhị phân?"]

    Mục đích: Mỗi sub-query sẽ retrieve một nhóm chunk riêng,
    tổng hợp lại cho kết quả toàn diện hơn.

    Args:
        query: Câu hỏi gốc của sinh viên.

    Returns:
        Danh sách các câu hỏi nhỏ hơn đã được tách ra.
        Nếu câu hỏi đã đơn giản, trả về list chỉ chứa câu hỏi gốc.
    """
    raw = _call_llm(
        user_prompt=query,
        system_prompt=_DECOMPOSE_SYSTEM_PROMPT,
        temperature=0.2,
    )

    # Parse JSON array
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
        return [query]

    # Validate: phải là list[str]
    if not isinstance(result, list) or not all(isinstance(q, str) for q in result):
        logger.warning(
            "decompose_query unexpected format, returning original | result=%s",
            result,
        )
        return [query]

    # Giới hạn tối đa 4 sub-queries
    result = result[:10]

    # Nếu OpenAI trả về rỗng, fallback về câu hỏi gốc
    if not result:
        return [query]

    logger.info(
        "decompose_query | original=%s | sub_queries=%d",
        query[:80], len(result),
    )
    return result


# ---------------------------------------------------------------------------
# Chiến lược 2: HyDE (Hypothetical Document Embeddings)
# ---------------------------------------------------------------------------

def hyde_query(query: str) -> str:
    """Sinh ra một câu trả lời giả định cho query, dùng để embed thay vì embed câu hỏi.

    Tại sao: Embedding của một đoạn văn trả lời thường gần với các chunk
    liên quan hơn là embedding của câu hỏi. Kỹ thuật này gọi là HyDE
    (Hypothetical Document Embeddings).

    Args:
        query: Câu hỏi gốc của sinh viên.

    Returns:
        Một đoạn văn ngắn (giả định) trả lời cho câu hỏi,
        dùng để embed thay cho câu hỏi gốc.
    """
    try:
        result = _call_llm(
            user_prompt=query,
            system_prompt=_HYDE_SYSTEM_PROMPT,
            temperature=0.5,
            max_tokens=400,
        )
    except RuntimeError:
        logger.warning(
            "hyde_query failed, returning original query | query=%s",
            query[:80],
        )
        return query

    # Nếu OpenAI trả về rỗng, fallback
    if not result:
        return query

    logger.info(
        "hyde_query | query=%s | hypothesis_len=%d",
        query[:80], len(result),
    )
    return result


# ---------------------------------------------------------------------------
# Chiến lược 3: Step-Back
# ---------------------------------------------------------------------------

def step_back_query(query: str) -> str:
    """Sinh ra một phiên bản tổng quát hơn của câu hỏi để retrieve ngữ cảnh rộng hơn.

    VD: "Cách xoay AVL tree khi mất cân bằng?" → "Cây tự cân bằng là gì?"

    Mục đích: Retrieve thêm kiến thức nền tảng giúp LLM trả lời sâu hơn.

    Args:
        query: Câu hỏi cụ thể của sinh viên.

    Returns:
        Câu hỏi đã được tổng quát hóa.
    """
    try:
        result = _call_llm(
            user_prompt=query,
            system_prompt=_STEP_BACK_SYSTEM_PROMPT,
            temperature=0.3,
            max_tokens=200,
        )
    except RuntimeError:
        logger.warning(
            "step_back_query failed, returning original query | query=%s",
            query[:80],
        )
        return query

    # Nếu OpenAI trả về rỗng, fallback
    if not result:
        return query

    logger.info(
        "step_back_query | original=%s | generalized=%s",
        query[:60], result[:60],
    )
    return result


# ---------------------------------------------------------------------------
# Dispatcher
# ---------------------------------------------------------------------------

_VALID_STRATEGIES = {"decompose", "hyde", "step_back"}


def transform_query(query: str, strategy: str = "decompose") -> list[str]:
    """Hàm dispatcher: chọn chiến lược transform và trả về list câu truy vấn.

    Hỗ trợ ba chiến lược:
    - "decompose": Tách thành nhiều sub-queries.
    - "hyde": Sinh hypothetical answer, trả về list chứa một phần tử.
    - "step_back": Sinh câu hỏi tổng quát, trả về list chứa một phần tử.

    Args:
        query: Câu hỏi gốc của sinh viên.
        strategy: Một trong "decompose", "hyde", "step_back".

    Returns:
        Danh sách câu truy vấn đã được transform.

    Raises:
        ValueError: Nếu strategy không nằm trong danh sách hỗ trợ.
    """
    if strategy not in _VALID_STRATEGIES:
        raise ValueError(
            f"Strategy '{strategy}' không hợp lệ. "
            f"Chọn một trong: {', '.join(sorted(_VALID_STRATEGIES))}"
        )

    logger.info(
        "transform_query | strategy=%s | query=%s", strategy, query[:80]
    )

    if strategy == "decompose":
        return decompose_query(query)

    if strategy == "hyde":
        return [hyde_query(query)]

    # strategy == "step_back"
    return [step_back_query(query)]

if __name__ == "__main__":
    print(transform_query(query = """Cây nhị phân là gì? Cây nhị phân BST là gì? Cây đỏ đen là gì? Cây phân loại decesion tree là gì? Cây cối là gì"""))
