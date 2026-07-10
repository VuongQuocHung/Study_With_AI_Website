# ai-service — Lõi AI của VPStudy

Microservice **FastAPI (Python 3.12)** chứa toàn bộ phần AI của hệ thống:
**BKT** (theo dõi mức nắm vững theo từng topic), **FSRS** (lập lịch ôn tập theo
lặp lại ngắt quãng) và **Content/RAG** (sinh lý thuyết + flashcard + quiz và
chatbot hỏi-đáp theo giáo trình).

Service này **không giữ state riêng**: MongoDB Atlas là *source of truth*. Backend
(Express) ghi `exam_attempts`, còn ai-service đọc bài làm rồi cập nhật
`user_topic_states` (nhánh `bkt` và `fsrs`). Xem thêm luồng tổng thể ở
[`README.md`](../README.md) và [`docs/bkt-fsrs-pipeline.md`](../docs/bkt-fsrs-pipeline.md)
tại root repo.

## Vai trò trong kiến trúc

```
backend (Express) ──ghi──▶ exam_attempts ──┐
                                            │  (đọc)
frontend ──gọi trực tiếp──▶ ai-service ─────┼──▶ MongoDB Atlas
                             (FastAPI)      │      • topics (bkt_default_params)
                                            └──▶  • user_topic_states { bkt, fsrs }
                                                   • courses
                             │
                             └──▶ Qdrant + BM25 + Cohere + OpenAI (RAG)
```

- **Backend** gọi ai-service kiểu *fire-and-forget* sau khi sinh viên nộp bài:
  `POST /bkt/.../process` → `POST /fsrs/initialize-from-bkt`.
- **Frontend** gọi thẳng ai-service cho phần sinh nội dung, chatbot, lộ trình ôn
  tập và tiến độ môn học.

## Công nghệ

| Nhóm | Thư viện |
|------|----------|
| Web | FastAPI, Uvicorn, Pydantic v2, pydantic-settings |
| DB | PyMongo (MongoDB Atlas) |
| LLM | OpenAI SDK (`gpt-4o-mini` mặc định) |
| RAG | LangChain, Qdrant (vector DB), rank-bm25 (sparse), Cohere reranker, docling (PDF/DOCX→Markdown) |
| Toán học | NumPy, SciPy (BKT), công thức FSRS thuần Python |

Danh sách đầy đủ trong [`requirements.txt`](requirements.txt).

## Cấu trúc thư mục

```
ai-service/
├── src/
│   ├── main.py                     # FastAPI app: CORS + mount router + /health
│   │
│   ├── api/                        # Tầng HTTP (router mỏng, gọi xuống modules)
│   │   ├── bkt_router.py           # POST /bkt/exam-attempts/{id}/process
│   │   ├── fsrs_router.py          # /fsrs/review, /initialize-from-bkt, /due-topics,
│   │   │                           #   /study-plan/{id}, /course-progress/{id}
│   │   ├── content_router.py       # POST /content/generate, POST /content/ask (streaming)
│   │   └── exam_router.py          # POST /exam/generate — ⚠️ CHƯA mount trong main.py
│   │
│   ├── core/
│   │   ├── config.py               # Settings (.env): MONGODB_URL, ALLOWED_ORIGINS, FSRS_*
│   │   └── schemas.py              # Pydantic schemas dùng chung
│   │
│   └── modules/                    # Business logic — tách hẳn khỏi FastAPI
│       ├── bkt/
│       │   ├── model.py            # Công thức BKT thuần: update_p_know, mastery_level_for
│       │   ├── tracker.py          # BKTAttemptProcessor: đọc attempt → cập nhật từng topic
│       │   ├── repository.py       # Truy cập Mongo: exam_attempts, topics, user_topic_states
│       │   └── schemas.py          # BKTAttemptResult, BKTTopicUpdate
│       │
│       ├── fsrs/
│       │   ├── scheduler.py        # Thuật toán FSRS thuần (review, init_from_mastery)
│       │   ├── service.py          # FSRSService: review / init-from-bkt / due / study-plan / progress
│       │   ├── repository.py       # Truy cập user_topic_states.fsrs, courses, topics
│       │   ├── models.py           # FSRSState, Rating (again/hard/good/easy)
│       │   └── schemas.py          # FSRSTopicSchedule, StudyPlanResponse, CourseProgressResponse...
│       │
│       └── content/                # RAG pipeline
│           ├── rag_engine.py       # Facade: answer_stream(), create_study_package()
│           ├── ingestion/          # loader (docling) → chunker → metadata → pipeline
│           ├── embedding/          # OpenAI / Gemini embedder
│           ├── indexing/           # BM25 sparse index
│           ├── vectordb/           # Qdrant client
│           ├── retrieval/          # hybrid search + RRF fusion + rerank + compress
│           ├── generation/         # OpenAI client, prompt_builder, generation_pipeline
│           ├── output/             # content_generator, flashcard_generator, quiz_generator
│           ├── student/            # StudentProfile (JSON trong data/profiles/)
│           └── models/schemas.py   # StudyPackage, Quiz, Question, Flashcard, ReviewSession
│
├── data/                           # profiles/, bm25_index/... (mount volume trong Docker)
├── raw_data/                       # Tài liệu giáo trình nguồn để ingest
├── tests/                          # pytest
├── requirements.txt
├── Dockerfile
└── .env.example
```

Nguyên tắc kiến trúc: **router → service/module → repository**. Phần toán học
(`bkt/model.py`, `fsrs/scheduler.py`) không biết gì về MongoDB hay FastAPI nên dễ
test độc lập. Mọi thao tác DB gom trong `repository.py`.

## Ba nhóm chức năng

### 1. 🧠 BKT — Bayesian Knowledge Tracing (`modules/bkt`)

Ước lượng xác suất sinh viên đã nắm một topic, `p_know ∈ [0,1]`, cập nhật theo
batch câu trả lời của topic trong một attempt bằng 4 tham số (`p_init`, `p_transit`,
`p_slip`, `p_guess` — lấy từ `topics.bkt_default_params`, fallback về mặc định).

Công thức (`bkt/model.py`):

```
Likelihood theo toàn bộ batch:
  P(batch|know), P(batch|unknown)
Bayes sau batch:
  posterior = p·P(batch|know) / [p·P(batch|know) + (1-p)·P(batch|unknown)]
Học thêm (transition) một lần sau batch:
  p_know_mới = posterior + (1 - posterior)·transit
```

Guardrail: attempt accuracy `< 20%` không được tăng `p_know`; accuracy `< 40%`
không được tăng `mastery_level`; mỗi attempt chỉ được tăng tối đa 1 level
(`weak` → tối đa `average`, `average` → tối đa `good`, ...). Nếu topic đã tăng
level trong ngày hiện tại, các lần submit lại cùng ngày không được tăng tiếp;
kết quả xấu vẫn có thể kéo level xuống.

Ngưỡng `mastery_level` (`mastery_level_for`):

| p_know | Level | Ôn bắt buộc? |
|--------|-------|:---:|
| < 0.40 | `weak` (Yếu) | ✅ |
| 0.40–0.60 | `average` (Trung bình) | ✅ |
| 0.60–0.75 | `good` (Tốt) | ✅ |
| 0.75–0.90 | `very_good` (Tốt) | — (optional) |
| ≥ 0.90 | `excellent` (Thành thạo) | — (optional) |

`BKTAttemptProcessor.process_attempt()` chỉ chạy cho attempt `submitted` hoặc
`timed_out`; câu bỏ trống được tính như trả lời sai (nhưng đếm riêng ở
`skipped_observations`); một câu gắn nhiều topic → mỗi topic một observation.

### 2. 📅 FSRS — Free Spaced Repetition Scheduler (`modules/fsrs`)

Tính thời điểm ôn tiếp theo (`due_at`) theo forgetting curve, lưu vào
`user_topic_states.fsrs`. `FSRSService` cung cấp:

- **`review_topic`** — cập nhật state sau một lần ôn thật (rating again/hard/good/easy);
  topic quiz map accuracy thành rating rồi gọi review để cập nhật `due_at` thật.
- **`initialize_from_bkt`** — sau khi BKT chạy xong, khởi tạo lịch ôn dựa trên
  `mastery_level` hiện tại (topic yếu → ôn sớm).
- **`get_due_topics`** — các topic đã tới hạn.
- **`get_study_plan`** — **lộ trình ôn tập**: `scheduled` (weak/average/good, sắp
  theo `p_mastery` thấp nhất trước) và `optional` (very_good/excellent, gắn cờ
  `is_stale` nếu > 60 ngày chưa ôn).
- **`get_course_progress`** — % topic đã chắc (very_good/excellent) theo từng môn,
  cho dashboard.

Tham số cấu hình qua `.env`: `FSRS_REQUEST_RETENTION` (0.9), `FSRS_MAX_INTERVAL_DAYS`
(365), `FSRS_AVERAGE_INIT_DELAY_HOURS` (4).

### 3. 📖 Content / RAG (`modules/content`)

Pipeline: **ingest** (docling load → chunk → sinh metadata → embed → Qdrant + BM25)
→ **retrieve** (hybrid semantic + BM25, RRF fusion, rerank Cohere, nén ngữ cảnh)
→ **generate** (OpenAI). `RAGEngine` là facade với hai điểm vào:

- **`create_study_package(student_id, topic)`** → `StudyPackage`: bài lý thuyết
  (Markdown) + flashcards + quiz (theo level sinh viên) + spaced_repetition_plan.
  `topic_id` được resolve sang `topics.name` trước khi đưa vào RAG.
- **`answer_stream(student_id, question)`** → chatbot hỏi-đáp trả lời **token
  streaming** dựa trên giáo trình.

> ℹ️ `StudentProfile` hiện lưu file JSON trong `data/profiles/` (không phải Mongo).

## Data model liên quan (MongoDB Atlas)

| Collection | ai-service dùng để |
|-----------|--------------------|
| `exam_attempts` | đọc `answers` chấm BKT |
| `topics` | đọc `bkt_default_params`, `name` (resolve cho RAG) |
| `courses` | đọc `name/icon/color` cho study-plan & progress |
| `user_topic_states` | đọc/ghi state `bkt` và `fsrs` (đây là output chính) |

## API Endpoints

Base: `http://localhost:8001` (Docker) hoặc `--port` khi chạy uvicorn.

| Method | Path | Mô tả |
|--------|------|-------|
| GET | `/health` | `{ "status": "ok", "service": "ai-service" }` |
| GET | `/docs`, `/redoc` | Swagger UI / ReDoc |
| POST | `/api/v1/bkt/exam-attempts/{exam_attempt_id}/process` | Chạy BKT cho một bài đã nộp |
| POST | `/api/v1/fsrs/review` | Cập nhật lịch sau một lần ôn `{ user_id, course_id, topic_id, rating, reviewed_at? }` |
| POST | `/api/v1/fsrs/initialize-from-bkt` | Khởi tạo lịch từ BKT `{ user_id, course_id }` |
| GET | `/api/v1/fsrs/due-topics` | Topic tới hạn — query `user_id`, `course_id?`, `limit=20` |
| GET | `/api/v1/fsrs/study-plan/{student_id}` | Lộ trình ôn tập (scheduled + optional) |
| GET | `/api/v1/fsrs/course-progress/{student_id}` | % hoàn thành từng môn |
| POST | `/api/v1/content/generate` | Sinh gói ôn tập `{ student_id?, topic_id }` |
| POST | `/api/v1/content/ask` | Chatbot RAG (**streaming** `text/plain`) `{ question, student_id?, subject?, topic? }` |

> ⚠️ `exam_router` (`POST /api/v1/exam/generate`) đã có code trong
> [`src/api/exam_router.py`](src/api/exam_router.py) nhưng **chưa được
> `include_router`** trong [`src/main.py`](src/main.py) → hiện chưa gọi được. Thêm
> dòng mount tương ứng để bật.

## Cấu hình `.env`

Copy từ [`.env.example`](.env.example) rồi điền. Các biến quan trọng:

```bash
# App / DB
MONGODB_URL=mongodb+srv://<user>:<pass>@<cluster>/   # bắt buộc — BKT/FSRS cần
# MONGODB_DB_NAME mặc định "VinUni-Study-app" (đặt trong code)

# LLM & RAG (cho module content)
OPENAI_API_KEY=
QDRANT_URL=
QDRANT_API_KEY=
COHERE_API_KEY=
```

> Kết nối Mongo được tạo *lazy* (chỉ khi endpoint BKT/FSRS được gọi lần đầu), nên
> service vẫn start được khi chưa có DB — nhưng gọi API sẽ lỗi nếu thiếu `MONGODB_URL`.

## Chạy & test

Khuyến nghị chạy cả stack bằng Docker Compose ở root repo (xem
[`README.md`](../README.md)). Chạy riêng service này để phát triển:

```bash
cd ai-service
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env        # điền MONGODB_URL, OPENAI_API_KEY, QDRANT_*, COHERE_API_KEY
uvicorn src.main:app --reload --port 8001

# Test
pytest tests/ -v
```

Swagger UI: http://localhost:8001/docs
