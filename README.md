# AI Learning Platform — Hệ thống học tập thông minh cho sinh viên PTIT

Nền tảng hỗ trợ sinh viên CNTT ôn tập 5 môn học (Cấu trúc dữ liệu & Giải thuật,
Cơ sở dữ liệu, Mạng máy tính, Hệ điều hành, Lập trình hướng đối tượng) bằng AI:
đánh giá năng lực đầu vào, theo dõi mức độ thành thạo theo từng chủ đề, tự động
lên lịch ôn tập, và sinh nội dung/quiz/flashcard cá nhân hóa theo đúng chủ đề
sinh viên còn yếu.

Dự án thực hiện trong khuôn khổ **AI20K Build Cohort 2**.

## Kiến trúc tổng quan

```
┌─────────────────┐        HTTP/JSON         ┌──────────────────────────┐
│     frontend     │ ───────────────────────▶ │       ai-service          │
│  React + Vite    │   /api/v1/...            │  FastAPI (Python 3.12)    │
│  (port 5173)      │ ◀─────────────────────── │  (port 8000)               │
└─────────────────┘                          └──────────────────────────┘
                                                        │
                                  ┌─────────────────────┼─────────────────────┐
                                  ▼                     ▼                     ▼
                              BKT module           FSRS module          Content module
                         (mức độ thành thạo    (lập lịch ôn tập     (RAG: retrieval +
                          theo từng topic)       theo forgetting      generation bằng
                                                  curve)                LLM — OpenAI)
```

Hai service độc lập, giao tiếp qua REST API (xem chi tiết endpoint trong
[`ai-service/README.md`](ai-service/README.md)). Luồng nghiệp vụ chính:

1. Sinh viên làm **bài đánh giá năng lực đầu vào** (50 câu/môn, lấy từ ngân hàng
   câu hỏi) → mỗi câu được gắn nhãn 1+ "topic" theo đúng taxonomy của môn đó.
2. **BKT** (Bayesian Knowledge Tracing) cập nhật xác suất thành thạo `P(L)` cho
   từng topic sau mỗi câu trả lời, phân loại topic thành Yếu / Trung bình / Tốt
   / Thành thạo.
3. **FSRS** (Free Spaced Repetition Scheduler) nhận các topic Yếu/Trung bình và
   tính lịch ôn tập tiếp theo (next review date) theo forgetting curve; topic
   Tốt/Thành thạo không bị ép lịch, chỉ được gợi ý ôn thêm nếu lâu chưa đụng tới.
4. Trang **"Lộ trình ôn tập"** ở frontend hiển thị danh sách topic theo đúng thứ
   tự ưu tiên đó.
5. Khi sinh viên bấm vào một topic, **module Content (RAG)** retrieve tài liệu
   giáo trình liên quan rồi dùng LLM sinh ra: 1 bài lý thuyết (Markdown) + 10
   flashcard + 1 bài mini quiz (10 câu, có giải thích) — tất cả cho đúng topic
   đó.
6. Làm xong mini quiz, kết quả được ghi lại vào BKT → vòng lặp quay lại bước 2,
   cập nhật lộ trình ôn tập theo đúng tiến bộ thực tế của sinh viên.

Ngoài ra còn có chatbot Q&A (RAG, hỏi-đáp tự do dựa trên giáo trình) và module
sinh đề thi (Exam Generation) độc lập với luồng trên.

## Tính năng chính

| Tính năng | Mô tả |
|---|---|
| 🧪 Đánh giá năng lực đầu vào | 5 môn × 50 câu trắc nghiệm, chấm tự động, cập nhật BKT theo từng topic |
| 🧠 BKT — Theo dõi kiến thức | Bayesian update P(L) sau mỗi câu trả lời, không chỉ tại lúc đánh giá mà cả khi luyện tập sau đó |
| 📅 FSRS — Lịch ôn tập | Tự lên lịch ôn cho topic còn yếu, không lập lịch cho topic đã chắc (tránh ôn lãng phí) |
| 🗺️ Lộ trình ôn tập cá nhân hóa | Danh sách topic ưu tiên, cập nhật theo thời gian thực sau mỗi lần luyện tập |
| 📖 Sinh nội dung bằng RAG | Bài lý thuyết + flashcard + quiz được LLM sinh trực tiếp từ giáo trình, theo đúng topic sinh viên cần ôn |
| 💬 Chatbot hỏi-đáp | Trả lời câu hỏi tự do của sinh viên dựa trên tài liệu giáo trình (RAG) |
| 📝 Sinh đề thi | Tạo câu hỏi trắc nghiệm theo môn/độ khó khi ngân hàng đề không đủ |

## Cấu trúc dự án

```
.
├── frontend/        # React + TypeScript + Vite — UI cho sinh viên
├── ai-service/       # FastAPI — BKT, FSRS, RAG content generation, exam
├── docs/             # Tài liệu kiến trúc, pipeline (xem docs/bkt-fsrs-pipeline.md)
├── scripts/          # Hook log AI tool (yêu cầu của khóa học, xem mục dưới)
├── JOURNAL.md        # Nhật ký tuần — sản phẩm & học hỏi
└── WORKLOG.md        # Quyết định kỹ thuật, phân công việc
```

Chi tiết kiến trúc/API từng phần:
- [`ai-service/README.md`](ai-service/README.md) — module BKT/FSRS/Content/Exam, API endpoints
- [`docs/bkt-fsrs-pipeline.md`](docs/bkt-fsrs-pipeline.md) — luồng BKT → FSRS chi tiết, kèm các case cụ thể

## Quick Start

Cần chạy **cả 2 service** song song (2 terminal riêng).

### 1. Backend — ai-service

```bash
cd ai-service
pip install -r requirements.txt
cp .env.example .env        # điền OPENAI_API_KEY, QDRANT_URL, COHERE_API_KEY...
uvicorn src.main:app --reload --port 8000
```

Swagger UI: http://localhost:8000/docs

### 2. Frontend

```bash
cd frontend
npm install
cp .env.example .env        # VITE_API_BASE_URL=http://localhost:8000
npm run dev
```

Mở http://localhost:5173

> ⚠️ Nếu chạy `npm run dev` nhiều lần, Vite có thể tự đổi cổng (5174, 5175...).
> Backend đã whitelist sẵn các cổng này trong CORS — nếu vẫn lỗi CORS, kiểm tra
> `ai-service/src/core/config.py` (`ALLOWED_ORIGINS`).

### 3. Chạy test (ai-service)

```bash
cd ai-service && pytest tests/ -v
```

---

## Hạ tầng khóa học (AI20K Build Cohort 2)

Phần dưới đây là yêu cầu chung của khóa học, áp dụng cho mọi team — không phải
phần mô tả sản phẩm.

### Cài hook log AI

**Linux / macOS / Git Bash:**
```bash
bash scripts/setup_hooks.sh
```

**Windows PowerShell:**
```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup_hooks.ps1
```

Sau đó cấu hình `.env` ở root (khác với `.env` của `ai-service/`):
```bash
cp .env.example .env   # điền AI_LOG_SERVER, AI_LOG_API_KEY do giảng viên cấp
```

Prompt và tool call được **tự động log** khi dùng các AI tool được hỗ trợ
(Claude Code, Cursor, Codex, Gemini, Antigravity, Copilot) — không cần thao
tác thêm sau khi chạy `setup_hooks`. Với ChatGPT/web tool khác, log thủ công:

```bash
bash scripts/_pyrun.sh scripts/log_manual.py --tool chatgpt --prompt "<việc đã làm>"
```

Yêu cầu Python: một trong `python3` / `python` / `py` có sẵn trên PATH.

### Weekly Journal

Cập nhật **[JOURNAL.md](./JOURNAL.md)** cuối mỗi tuần: tính năng đã ship, AI
tool đã dùng và giúp gì, vấn đề khó nhất và cách giải quyết, điều sẽ làm khác
đi, kế hoạch tuần sau. **Phải cập nhật trước mỗi PR.**

### Worklog

Cập nhật **[WORKLOG.md](./WORKLOG.md)** mỗi khi team có quyết định kỹ thuật,
phân công việc, brainstorm hướng giải quyết, hoặc fix bug quan trọng (ghi rõ
root cause).
