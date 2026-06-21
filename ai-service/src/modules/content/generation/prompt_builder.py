"""Prompt Builder — xây dựng prompt cho từng use case gửi Gemini.

Mỗi hàm build_*_prompt() trả về một chuỗi prompt hoàn chỉnh bao gồm:
    - System instruction (vai trò, ngôn ngữ, tone)
    - Context (chunks đã retrieve, đánh số [1], [2]...)
    - Thông tin sinh viên (level, weak topics)
    - Yêu cầu output format (Markdown hoặc JSON)

Tất cả prompt đều bằng tiếng Việt để phù hợp với đối tượng sinh viên VN.
"""

from __future__ import annotations

from models.schemas import SearchResult
from student.profile import StudentProfile


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _format_chunks_context(chunks: list[SearchResult]) -> str:
    """Chuyển danh sách chunks thành chuỗi context đánh số [1], [2], ...

    Mỗi chunk được format thành:
        [i] (section: tiêu_đề)
        Nội dung chunk...

    Args:
        chunks: Danh sách SearchResult từ retrieval pipeline.

    Returns:
        Chuỗi context đã format, sẵn sàng chèn vào prompt.
    """
    if not chunks:
        return "(Không có ngữ cảnh nào được tìm thấy.)"

    parts: list[str] = []
    for i, chunk in enumerate(chunks, start=1):
        header = f"[{i}]"
        if chunk.section_title:
            header += f" (section: {chunk.section_title})"
        parts.append(f"{header}\n{chunk.content}")

    return "\n\n".join(parts)


def _get_level_instruction(profile: StudentProfile) -> str:
    """Tạo hướng dẫn điều chỉnh độ sâu theo level sinh viên.

    Args:
        profile: Profile sinh viên.

    Returns:
        Chuỗi hướng dẫn cho Gemini về cách giải thích.
    """
    level = profile.get_ability_level() or "beginner"

    level_guides = {
        "beginner": (
            "Sinh viên ở trình độ CƠ BẢN. Hãy:\n"
            "- Giải thích từng bước, chậm rãi, dùng ngôn ngữ đơn giản\n"
            "- Định nghĩa mọi thuật ngữ chuyên ngành trước khi dùng\n"
            "- Dùng nhiều ví dụ minh họa trực quan\n"
            "- Tránh đi sâu vào chi tiết phức tạp"
        ),
        "intermediate": (
            "Sinh viên ở trình độ TRUNG BÌNH. Hãy:\n"
            "- Giải thích rõ ràng nhưng có thể dùng thuật ngữ chuyên ngành\n"
            "- Đưa ra ví dụ có độ phức tạp vừa phải\n"
            "- So sánh với các khái niệm liên quan khi cần\n"
            "- Có thể đề cập đến edge cases cơ bản"
        ),
        "advanced": (
            "Sinh viên ở trình độ NÂNG CAO. Hãy:\n"
            "- Đi thẳng vào nội dung chính, không cần giải thích cơ bản\n"
            "- Phân tích sâu: trade-offs, complexity, edge cases\n"
            "- Liên hệ với các pattern thiết kế hoặc bài toán thực tế\n"
            "- Có thể thảo luận về tối ưu hóa và best practices"
        ),
    }

    return level_guides.get(level, level_guides["beginner"])


def _get_bloom_distribution(profile: StudentProfile) -> str:
    """Tạo phân bổ cấp độ Bloom cho quiz theo level sinh viên.

    Args:
        profile: Profile sinh viên.

    Returns:
        Chuỗi mô tả phân bổ Bloom levels.
    """
    level = profile.get_ability_level() or "beginner"

    distributions = {
        "beginner": (
            "Phân bổ cấp độ Bloom:\n"
            "- 30% \"ghi nhớ\" (nhận diện, liệt kê)\n"
            "- 30% \"hiểu\" (giải thích, mô tả)\n"
            "- 40% \"áp dụng\" (giải bài tập đơn giản)"
        ),
        "intermediate": (
            "Phân bổ cấp độ Bloom:\n"
            "- 30% \"hiểu\" (giải thích, so sánh)\n"
            "- 40% \"áp dụng\" (viết code, giải bài tập)\n"
            "- 30% \"phân tích\" (phân tích cấu trúc, tìm lỗi)"
        ),
        "advanced": (
            "Phân bổ cấp độ Bloom:\n"
            "- 20% \"áp dụng\" (bài tập nâng cao)\n"
            "- 40% \"phân tích\" (debug, tối ưu hóa)\n"
            "- 40% \"đánh giá\" (so sánh trade-offs, đề xuất giải pháp)"
        ),
    }

    return distributions.get(level, distributions["beginner"])


# ---------------------------------------------------------------------------
# 1. QA Prompt — trả lời câu hỏi của sinh viên
# ---------------------------------------------------------------------------


def build_qa_prompt(
    query: str, chunks: list[SearchResult], profile: StudentProfile
) -> str:
    """Xây dựng prompt để trả lời câu hỏi của sinh viên.

    Prompt bao gồm:
    - Vai trò: gia sư, ngôn ngữ tiếng Việt, giải thích theo level của sinh viên
    - Ngữ cảnh: các chunk đã retrieve, đánh số [1], [2]... để trích dẫn
    - Câu hỏi của sinh viên
    - Yêu cầu format output: trả lời bằng Markdown, trích dẫn nguồn

    Args:
        query: Câu hỏi gốc của sinh viên.
        chunks: Danh sách chunk đã qua retrieval pipeline.
        profile: Profile sinh viên để điều chỉnh độ sâu giải thích.

    Returns:
        Chuỗi prompt hoàn chỉnh sẵn sàng gửi cho Gemini.
    """
    context = _format_chunks_context(chunks)
    level_instruction = _get_level_instruction(profile)

    return f"""\
Bạn là gia sư AI chuyên ngành Công nghệ Thông tin, trả lời bằng tiếng Việt.

## Thông tin sinh viên:
{level_instruction}

## Ngữ cảnh từ tài liệu:
{context}

## Quy tắc trả lời:
1. CHỈ sử dụng thông tin từ ngữ cảnh ở trên. Nếu ngữ cảnh không đủ \
để trả lời, hãy nói rõ "Tài liệu không đề cập đến vấn đề này".
2. Trích dẫn nguồn bằng cách ghi [1], [2]... tương ứng với số chunk.
3. Trả lời bằng Markdown: dùng heading, bold, code block khi cần.
4. Nếu câu hỏi liên quan đến code, hãy đưa ra ví dụ code minh họa.
5. Kết thúc bằng phần "📚 Nguồn tham khảo" liệt kê các chunk đã dùng.

## Câu hỏi của sinh viên:
{query}
"""


# ---------------------------------------------------------------------------
# 2. Study Content Prompt — sinh nội dung ôn tập
# ---------------------------------------------------------------------------


def build_study_content_prompt(
    topic: str, chunks: list[SearchResult], profile: StudentProfile
) -> str:
    """Xây dựng prompt để sinh nội dung ôn tập cho một chủ đề.

    Prompt yêu cầu Gemini sinh ra: định nghĩa, giải thích từng bước,
    ví dụ minh họa phù hợp với level của sinh viên, và đoạn code nếu cần.

    Args:
        topic: Chủ đề cần sinh nội dung ôn tập.
        chunks: Danh sách chunk liên quan đến topic.
        profile: Profile sinh viên để điều chỉnh nội dung.

    Returns:
        Chuỗi prompt hoàn chỉnh sẵn sàng gửi cho Gemini.
    """
    context = _format_chunks_context(chunks)
    level_instruction = _get_level_instruction(profile)

    return f"""\
Bạn là giảng viên đại học chuyên ngành CNTT, viết bằng tiếng Việt.

## Nhiệm vụ:
Tạo bài ôn tập hoàn chỉnh cho chủ đề: **{topic}**

## Thông tin sinh viên:
{level_instruction}

## Ngữ cảnh từ tài liệu:
{context}

## Cấu trúc bài ôn tập (bắt buộc theo thứ tự):

### 1. Tổng quan
Giới thiệu ngắn gọn chủ đề, tại sao cần học, ứng dụng thực tế.

### 2. Kiến thức cốt lõi
Giải thích các khái niệm quan trọng. Dùng bullet points, bảng so sánh \
nếu cần. Mỗi khái niệm phải có định nghĩa rõ ràng.

### 3. Ví dụ minh họa
Đưa ra ít nhất 2 ví dụ cụ thể. Nếu chủ đề liên quan đến lập trình, \
hãy viết code kèm giải thích từng dòng.

### 4. Lỗi thường gặp
Liệt kê 2-3 lỗi phổ biến mà sinh viên hay mắc phải và cách khắc phục.

### 5. Tóm tắt
Bullet points tóm tắt những điểm chính cần ghi nhớ.

## Quy tắc:
- CHỈ dựa trên ngữ cảnh từ tài liệu. Không bịa thông tin.
- Viết bằng Markdown với heading, code block, bold, bảng khi phù hợp.
- Trích dẫn nguồn [1], [2]... khi sử dụng thông tin từ chunk cụ thể.
"""


# ---------------------------------------------------------------------------
# 3. Flashcard Prompt — sinh flashcard từ nội dung ôn tập
# ---------------------------------------------------------------------------


def build_flashcard_prompt(study_notes: str, topic: str, n_cards: int) -> str:
    """Xây dựng prompt để sinh flashcard từ nội dung ôn tập.

    Yêu cầu Gemini trả về JSON list với mỗi item có: front, back, tag.
    Prompt chỉ rõ format JSON mong muốn để dễ parse.

    Args:
        study_notes: Nội dung ôn tập dạng Markdown (từ generate_study_notes).
        topic: Chủ đề chính để gắn tag cho flashcard.
        n_cards: Số lượng flashcard cần sinh.

    Returns:
        Chuỗi prompt hoàn chỉnh sẵn sàng gửi cho Gemini.
    """
    return f"""\
Bạn là chuyên gia tạo flashcard học thuật.

## Nhiệm vụ:
Tạo đúng {n_cards} flashcard từ nội dung ôn tập bên dưới.
Chủ đề chính: **{topic}**

## Nội dung ôn tập:
{study_notes}

## Quy tắc tạo flashcard:
1. Mỗi flashcard kiểm tra MỘT khái niệm duy nhất.
2. Mặt trước (front): câu hỏi ngắn gọn, rõ ràng.
3. Mặt sau (back): câu trả lời súc tích, đủ ý. Nếu cần code, \
viết code ngắn nhất có thể.
4. Tag: tên topic con cụ thể (tiếng Việt), VD: "Cây nhị phân", \
"Độ phức tạp thời gian".
5. Đa dạng loại câu hỏi: định nghĩa, so sánh, ứng dụng, code.
6. Viết bằng tiếng Việt (trừ thuật ngữ kỹ thuật giữ nguyên tiếng Anh).

## Định dạng đầu ra:
Chỉ trả về JSON array, KHÔNG kèm text giải thích, KHÔNG markdown.

[
    {{
        "front": "Cây nhị phân tìm kiếm (BST) là gì?",
        "back": "Cây nhị phân mà mỗi node có giá trị lớn hơn tất cả node \
trong cây con trái và nhỏ hơn tất cả node trong cây con phải.",
        "tag": "Cây nhị phân tìm kiếm"
    }},
    ...
]
"""


# ---------------------------------------------------------------------------
# 4. Quiz Prompt — sinh đề trắc nghiệm
# ---------------------------------------------------------------------------


def build_quiz_prompt(
    topic: str,
    chunks: list[SearchResult],
    profile: StudentProfile,
    n_questions: int,
) -> str:
    """Xây dựng prompt để sinh đề trắc nghiệm.

    Phân bổ câu hỏi theo cấp độ Bloom dựa vào level của sinh viên:
    - beginner: 60% Remember/Understand, 40% Apply
    - intermediate: 30% Understand, 40% Apply, 30% Analyze
    - advanced: 20% Apply, 40% Analyze, 40% Evaluate

    Yêu cầu Gemini trả về JSON list theo schema của Question model.

    Args:
        topic: Chủ đề chính của bài quiz.
        chunks: Danh sách chunk liên quan để làm ngữ cảnh.
        profile: Profile sinh viên để xác định phân bổ cấp độ Bloom.
        n_questions: Số lượng câu hỏi cần sinh.

    Returns:
        Chuỗi prompt hoàn chỉnh sẵn sàng gửi cho Gemini.
    """
    context = _format_chunks_context(chunks)
    bloom_distribution = _get_bloom_distribution(profile)

    return f"""\
Bạn là chuyên gia ra đề thi trắc nghiệm đại học.

## Nhiệm vụ:
Tạo đúng {n_questions} câu hỏi trắc nghiệm cho chủ đề: **{topic}**

## Ngữ cảnh từ tài liệu:
{context}

## {bloom_distribution}

## Quy tắc ra đề:
1. Mỗi câu hỏi có đúng 4 lựa chọn (A, B, C, D).
2. Chỉ có DUY NHẤT 1 đáp án đúng.
3. Các lựa chọn sai phải hợp lý (không quá vô nghĩa), \
đây là lỗi phổ biến mà sinh viên hay mắc.
4. CHỈ dựa trên ngữ cảnh từ tài liệu. Không bịa thông tin.
5. Nội dung câu hỏi và lựa chọn bằng tiếng Việt \
(trừ thuật ngữ kỹ thuật giữ tiếng Anh).
6. Mỗi câu phải ghi rõ bloom_level tương ứng.
7. Trường topic là topic con cụ thể (VD: "Cây AVL", "Độ phức tạp").
8. Trường explanation giải thích ngắn gọn vì sao đáp án đúng là đúng,
dựa trên ngữ cảnh tài liệu ở trên.

## Định dạng đầu ra:
Chỉ trả về JSON array, KHÔNG kèm text giải thích, KHÔNG markdown.

[
    {{
        "text": "Nội dung câu hỏi?",
        "options": [
            "Lựa chọn A",
            "Lựa chọn B",
            "Lựa chọn C",
            "Lựa chọn D"
        ],
        "correct_index": 0,
        "topic": "Tên topic con",
        "bloom_level": "hiểu",
        "explanation": "Vì sao đáp án đúng là đúng."
    }},
    ...
]
"""
