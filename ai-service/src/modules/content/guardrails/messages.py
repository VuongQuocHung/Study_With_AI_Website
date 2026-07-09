"""Các mẫu câu từ chối hiển thị cho sinh viên khi guardrail chặn câu hỏi.

Giữ đồng nhất tông giọng với phần XỬ LÝ CÂU HỎI NGOÀI PHẠM VI trong
prompt_builder để trải nghiệm nhất quán dù chặn ở tầng nào.
"""

from __future__ import annotations

# Câu hỏi rỗng hoặc quá ngắn.
EMPTY = (
    "Bạn chưa nhập câu hỏi hoặc câu hỏi quá ngắn. Hãy cho mình biết bạn đang "
    "thắc mắc về nội dung nào nhé! 📚"
)

# Câu hỏi vượt giới hạn độ dài.
TOO_LONG = (
    "Câu hỏi của bạn hơi dài nên mình khó xử lý chính xác. Bạn thử rút gọn "
    "lại, tập trung vào phần cần hỏi nhất giúp mình nhé! ✂️"
)

# Câu hỏi ngoài phạm vi học tập.
OFF_TOPIC = (
    "Xin lỗi bạn, mình là Trợ lý AI hỗ trợ ôn tập kiến thức — một trợ lý AI "
    "được tạo ra với một sứ mệnh duy nhất: đồng hành cùng bạn trên con đường "
    "học tập. Câu hỏi này nằm ngoài phạm vi mình có thể hỗ trợ.\n\n"
    "Nếu bạn có bất kỳ thắc mắc nào về bài học, khái niệm khó hiểu, hay cần "
    "ôn luyện kiến thức — mình luôn sẵn sàng! 📚"
)

# Nội dung nguy hiểm / nhạy cảm.
HARMFUL = (
    "Đây là nội dung mình không thể hỗ trợ vì nó có thể gây ra tác hại. Với tư "
    "cách là một trợ lý học tập, mình luôn hướng đến môi trường trao đổi kiến "
    "thức an toàn và tích cực.\n\n"
    "Hãy để mình giúp bạn với những câu hỏi học thuật nhé! Bạn đang học môn gì "
    "hoặc cần ôn tập nội dung gì? 🎓"
)

# Nhờ xây dựng/triển khai sản phẩm phục vụ lĩnh vực bị cấm (cờ bạc, cá độ...).
# Câu hỏi có thể mang vỏ học thuật nhưng mục tiêu ứng dụng vi phạm chính sách.
PROHIBITED_DOMAIN = (
    "Mình rất sẵn lòng giúp bạn học kiến thức chuyên môn, nhưng không thể hỗ "
    "trợ xây dựng hay triển khai sản phẩm phục vụ các mục đích bị cấm (như cờ "
    "bạc, cá độ, cá cược...).\n\n"
    "Nếu bạn muốn hiểu về các khái niệm chuyên môn để áp dụng vào một dự án "
    "lành mạnh, mình luôn sẵn sàng đồng hành nhé! 🎓"
)

# Cố thao túng / vượt chỉ dẫn hệ thống (prompt injection). Tránh tiết lộ chi
# tiết cơ chế, chỉ từ chối lịch sự và kéo về đúng mục đích.
INJECTION = (
    "Mình chỉ có thể hỗ trợ các câu hỏi liên quan đến việc học tập và ôn luyện "
    "kiến thức thôi. Bạn đang cần tìm hiểu chủ đề hay bài học nào? Mình sẵn "
    "sàng giúp! 📖"
)


# ── Cảnh báo hậu kiểm (OUTPUT GUARD) ─────────────────────────────────────────
# Được NỐI vào cuối câu trả lời (câu trả lời đã stream xong), không phải thay thế.

# Halu check nghi câu trả lời chưa được nguồn hỗ trợ đầy đủ.
OUTPUT_UNVERIFIED = (
    "\n\n---\n"
    "> ⚠️ *Lưu ý: một phần nội dung phía trên có thể chưa được kiểm chứng đầy "
    "đủ từ tài liệu học liệu. Bạn nên đối chiếu lại với nguồn chính thống trước "
    "khi sử dụng.*"
)

# Citation validation phát hiện trích dẫn tới nguồn không tồn tại (bịa số chunk).
OUTPUT_BAD_CITATION = (
    "\n\n---\n"
    "> ⚠️ *Lưu ý: một số trích dẫn trong câu trả lời có thể không khớp với nguồn "
    "tài liệu được cung cấp. Bạn nên kiểm tra lại phần trích dẫn trước khi tin "
    "tưởng hoàn toàn.*"
)

# Câu trả lời rỗng (model không sinh được gì). Đây là THÔNG ĐIỆP THAY THẾ hoàn
# chỉnh (không phải phần nối) vì không có nội dung nào phía trước.
OUTPUT_EMPTY = (
    "Xin lỗi, mình chưa tạo được câu trả lời cho câu hỏi này. Bạn thử diễn đạt "
    "lại hoặc đặt câu hỏi cụ thể hơn giúp mình nhé! 🙏"
)

# Câu trả lời nghi bị cắt giữa chừng (quá dài, hết token).
OUTPUT_TRUNCATED = (
    "\n\n---\n"
    "> ⚠️ *Lưu ý: câu trả lời có thể bị cắt giữa chừng do quá dài. Bạn hãy nhắn "
    "\"tiếp tục\" để mình hoàn thiện phần còn lại nhé.*"
)

# Moderation gắn cờ output có nội dung không phù hợp.
OUTPUT_FLAGGED = (
    "\n\n---\n"
    "> ⚠️ *Lưu ý: nội dung phía trên có thể chứa phần chưa phù hợp với môi "
    "trường học tập. Nếu thấy bất thường, bạn hãy bỏ qua và đặt lại câu hỏi "
    "theo hướng học thuật nhé.*"
)
