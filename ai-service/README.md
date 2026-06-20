# AI Service — Hệ thống AI học tập

FastAPI-based AI microservice cho hệ thống học tập sinh viên PTIT. Xem
[`docs/bkt-fsrs-pipeline.md`](../docs/bkt-fsrs-pipeline.md) ở root repo để biết
chi tiết luồng BKT → FSRS kèm các case cụ thể.

## Cấu trúc

```
ai-service/
├── src/
│   ├── api/                          # FastAPI routers
│   │   ├── assessment_router.py      # Đề đánh giá năng lực đầu vào + chấm điểm
│   │   ├── bkt_router.py             # Cập nhật/đọc mức thành thạo (BKT)
│   │   ├── fsrs_router.py            # Lịch ôn flashcard + lộ trình ôn tập (BKT→FSRS)
│   │   ├── content_router.py         # Sinh content/quiz/flashcard (RAG) + chatbot Q&A
│   │   └── exam_router.py            # Sinh đề thi bằng LLM
│   │
│   ├── modules/
│   │   ├── bkt/                      # Bayesian Knowledge Tracing
│   │   │   ├── model.py              # BKTParams, SkillState, BKTModel (Bayesian update)
│   │   │   ├── tracker.py            # StudentTracker — nhiều skill/student, đọc bkt_topics.json
│   │   │   ├── bkt_topics.json       # Taxonomy topic theo môn + tham số BKT từng topic
│   │   │   ├── topic_labels.py       # topic_id → tên tiếng Việt (dùng làm query cho RAG)
│   │   │   ├── registry.py           # In-memory tracker store theo student_id
│   │   │   └── fitting.py            # EM parameter fitting
│   │   │
│   │   ├── fsrs/                     # Free Spaced Repetition Scheduler
│   │   │   ├── scheduler.py          # FSRS v4 algorithm core
│   │   │   ├── models.py             # Card, ReviewLog
│   │   │   ├── bkt_bridge.py         # Map kết quả BKT → lịch FSRS (chỉ topic Yếu/Trung bình)
│   │   │   ├── registry.py           # In-memory card store theo student_id
│   │   │   └── optimizer.py          # Parameter optimization
│   │   │
│   │   ├── content/                  # RAG: retrieval + generation
│   │   │   ├── rag_engine.py         # Facade: answer(), create_study_package()
│   │   │   ├── ingestion/            # Load + chunk tài liệu giáo trình (PDF/Markdown)
│   │   │   ├── embedding/            # OpenAI/Gemini embedder
│   │   │   ├── indexing/             # BM25 sparse index
│   │   │   ├── vectordb/             # Qdrant client
│   │   │   ├── retrieval/            # Hybrid search (semantic + BM25) + rerank (Cohere/Jina)
│   │   │   ├── generation/           # OpenAI client, prompt builder, generation pipeline
│   │   │   ├── output/               # quiz_generator, flashcard_generator, content_generator
│   │   │   ├── student/              # StudentProfile (ability_level, weak_topics)
│   │   │   └── models/schemas.py     # StudyPackage, Quiz, Question, Flashcard, ReviewSession
│   │   │
│   │   └── exam/                     # Sinh đề thi
│   │       ├── generator.py          # Gọi LLM sinh câu hỏi theo môn/độ khó
│   │       ├── question_bank.py      # Đọc ngân hàng câu hỏi đánh giá năng lực (assessment_bank.json)
│   │       ├── difficulty.py         # Difficulty calibration (TODO)
│   │       └── validator.py          # Validate câu hỏi sinh ra (TODO)
│   │
│   ├── core/                         # Shared utilities
│   │   ├── config.py                 # App configuration (CORS, BKT/FSRS defaults...)
│   │   ├── llm_client.py             # OpenAI client wrapper dùng chung
│   │   ├── database.py
│   │   └── schemas.py                # Pydantic schemas dùng chung giữa các router
│   │
│   └── main.py                       # FastAPI app entry point
│
├── data/
│   ├── question_bank/assessment_bank.json   # 250 câu (5 môn × 50 câu), gắn topic_id theo bkt_topics.json
│   ├── bm25_index/                          # BM25 index đã build từ tài liệu giáo trình
│   └── profiles/                            # StudentProfile lưu theo student_id (JSON)
│
├── tests/                # test_bkt.py, test_fsrs.py, test_content.py, test_exam.py
├── requirements.txt
└── .env.example
```

> **Lưu ý lưu trữ**: `StudentTracker` (BKT) và `Card` (FSRS) hiện lưu **in-memory**
> theo `student_id` (xem `bkt/registry.py`, `fsrs/registry.py`) — mất khi restart
> service. Cần chuyển sang DB thật trước khi lên production.

## Luồng nghiệp vụ chính: BKT → FSRS → RAG content

1. **`POST /api/v1/assessment/submit`** — chấm bài đánh giá năng lực, gọi
   `StudentTracker.record_response()` cho từng topic, đồng thời đồng bộ lịch
   FSRS ngay cho các topic Yếu/Trung bình (`fsrs/bkt_bridge.sync_reviewed_skills`).
2. **`GET /api/v1/fsrs/study-plan/{student_id}`** — trả về lộ trình ôn tập:
   `scheduled` (Yếu/Trung bình, có `next_review` từ FSRS) và `optional`
   (Tốt/Thành thạo, gắn cờ `is_stale` nếu quá 60 ngày không ôn tới).
3. **`POST /api/v1/content/generate`** — nhận `topic_id`, resolve sang tên hiển
   thị (`bkt/topic_labels.py`), gọi `RAGEngine.create_study_package()`: retrieve
   tài liệu liên quan rồi dùng LLM sinh `study_notes` (Markdown) + 10 flashcard
   + 1 quiz 10 câu (có giải thích từng câu).
4. **`POST /api/v1/bkt/update`** — ghi nhận kết quả mini quiz sinh viên vừa làm
   (gắn `skill_id = topic_id`), khép lại vòng lặp: mastery mới → lịch FSRS mới
   → lộ trình ở bước 2 tự cập nhật.

## 4 nhóm chức năng AI

### 1. 🧠 BKT (Bayesian Knowledge Tracing) — Theo dõi kiến thức
- **Mục đích**: Theo dõi xác suất thành thạo P(L) cho từng topic theo thời gian
- **4 tham số/topic** (khai báo trong `bkt_topics.json`): P(L₀) init, P(T) learn rate, P(G) guess, P(S) slip
- **Cập nhật**: Bayesian posterior update sau mỗi câu trả lời (assessment hoặc quiz thường)
- **Output**: P(mastery) per topic, nhãn Yếu/Trung bình/Tốt/Thành thạo, danh sách topic cần ôn ưu tiên

### 2. 📅 FSRS (Free Spaced Repetition Scheduler) — Lập lịch ôn tập
- **Mục đích**: Tính thời điểm ôn tiếp theo cho topic còn yếu, tối đa hóa retention
- **Algorithm**: FSRS v4
- **Phạm vi áp dụng**: chỉ topic Yếu/Trung bình (xem `fsrs/bkt_bridge.py`) — topic đã chắc không bị ép lịch
- **Output**: next_review, stability, difficulty, retrievability

### 3. 📖 Content Generation + Q&A — Sinh nội dung & Trợ lý (RAG)
- **Mục đích**: Sinh bài ôn tập + quiz + flashcard theo đúng topic sinh viên cần, và trả lời câu hỏi tự do
- **Approach**: Hybrid retrieval (semantic + BM25) → rerank (Cohere/Jina) → generation (OpenAI)
- **Output**: `StudyPackage` (study_notes, flashcards, quiz, spaced_repetition_plan) hoặc câu trả lời Q&A kèm nguồn

### 4. 📝 Exam Generation — Sinh đề thi
- **Mục đích**: Tự động sinh câu hỏi trắc nghiệm theo môn/độ khó khi ngân hàng đề không đủ
- **Output**: Câu hỏi kèm 4 lựa chọn, đáp án đúng, giải thích, bloom_level

## BKT Algorithm

```
Bayesian Update sau mỗi câu trả lời:

1. Prior: P(L_t) = current mastery

2. Posterior (Bayes' rule):
   Nếu ĐÚNG:  P(L|obs) = P(L)×(1-P(S)) / [P(L)×(1-P(S)) + (1-P(L))×P(G)]
   Nếu SAI:   P(L|obs) = P(L)×P(S)     / [P(L)×P(S)     + (1-P(L))×(1-P(G))]

3. Transition (learning):
   P(L_{t+1}) = P(L|obs) + (1 - P(L|obs)) × P(T)
```

## API chính

| Method | Endpoint | Mô tả |
|---|---|---|
| GET | `/api/v1/assessment/subjects` | Danh sách môn có đề đánh giá năng lực |
| GET | `/api/v1/assessment/{subject}` | Lấy đề (không lộ đáp án đúng) |
| POST | `/api/v1/assessment/submit` | Chấm bài + cập nhật BKT + đồng bộ FSRS |
| POST | `/api/v1/bkt/update` | Cập nhật BKT từ một lượt luyện tập (quiz thường, mini quiz AI sinh...) |
| GET | `/api/v1/bkt/dashboard/{student_id}` | Toàn bộ mastery hiện tại của sinh viên |
| GET | `/api/v1/fsrs/study-plan/{student_id}` | Lộ trình ôn tập: scheduled + optional |
| POST | `/api/v1/content/generate` | Sinh study_notes + flashcard + quiz cho 1 topic_id |
| POST | `/api/v1/content/ask` | Chatbot Q&A dựa trên RAG |
| POST | `/api/v1/exam/generate` | Sinh đề thi bằng LLM |

Đầy đủ + schema request/response: xem Swagger UI khi chạy server.

## Quick Start

```bash
# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env

# Run development server
uvicorn src.main:app --reload --port 8000

# Run tests
pytest tests/ -v
```

## API Documentation
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`
