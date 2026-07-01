# AI Learning Platform — Hệ thống học tập thông minh cho sinh viên

> Demo: https://c2-app-164.onrender.com/
> Sinh viên đại học ôn tập dàn trải, lan man, ôn những bài tập không đúng năng lực của bản thân, không biết mình yếu chỗ nào → hãy đến với nền tảng VPStudy - Vin Practice Study - nền tảng sử dụng AI để đánh giá năng lực cũng như lên lộ trình ôn tập phù hợp với năng lực sinh viên.


## Vấn đề (Problem)

Sinh viên đại học ôn thi **kém hiệu quả** vì ba thói quen phổ biến:

   - **Học dồn vào phút chót:** Nhồi nhét ngay trước kỳ thi khiến kiến thức chỉ ở
   trí nhớ ngắn hạn, thi xong là quên, căng thẳng và mệt mỏi.
   - **Ôn lan man, không trọng tâm.** Không biết mình yếu chủ đề nào nên ôn dàn trải,
   ôn lại cả phần đã chắc trong khi bỏ quên phần thực sự hổng — tốn thời gian mà
   vẫn không an tâm. Điểm một bài kiểm tra chỉ là con số tổng, không chỉ ra được
   "bạn yếu phần cây nhị phân, ổn phần sắp xếp".
   - **Quên do không ôn lại đúng lúc.** Không ai nhắc ôn lại vào thời điểm tối ưu
   theo đường cong lãng quên (forgetting curve), nên kiến thức rơi rụng dần.

Các nền tảng quiz online hiện có chỉ *chấm điểm*, không *theo dõi mức nắm vững
theo từng chủ đề*, không *lập lịch ôn lại theo khoa học*, và không *dự báo được
độ sẵn sàng cho kỳ thi* — nên chưa giải quyết được gốc rễ vấn đề.

## Giải pháp (Solution)

**VPStudy** là nền tảng **AI ôn tập thích nghi**: dựa trên nội dung môn học và kết
quả luyện tập, hệ thống liên tục ước lượng sinh viên đang yếu chủ đề nào, ôn lại
đúng lúc và ôn đúng phần — thay vì học dồn và ôn lan man. Toàn bộ hoạt động ở mức
**từng chủ đề (topic)** thay vì từng môn, tạo thành vòng lặp khép kín **đo năng
lực → lập lịch → sinh nội dung → luyện tập → đo lại**:

- **Xác định kiến thức yếu (BKT).** Bayesian Knowledge Tracing cập nhật xác suất
  thành thạo `P(L)` cho từng topic sau *mỗi* câu trả lời (cả bài đánh giá đầu vào
  50 câu/môn lẫn khi luyện tập sau đó), phân loại Yếu / Trung bình / Tốt / Thành
  thạo — chỉ đúng vào chỗ cần ôn thay vì ôn tất cả.
- **Lập lịch ôn theo lặp lại ngắt quãng (FSRS).** Free Spaced Repetition Scheduler
  tính `next review date` theo forgetting curve để nhắc ôn lại đúng thời điểm sắp
  quên, tối ưu ghi nhớ dài hạn; topic đã chắc không bị ép lịch để tránh ôn lãng
  phí, chống cả học dồn lẫn ôn thừa.
- **Câu hỏi & nội dung ôn tập thích nghi (RAG).** Với mỗi topic cần ôn, hệ thống
  retrieve tài liệu giáo trình liên quan rồi dùng LLM sinh: 1 bài lý thuyết
  (Markdown) + 10 flashcard + 1 mini quiz (10 câu có giải thích) đúng topic đó,
  độ khó bám theo mức nắm vững hiện tại của sinh viên.
- **Theo dõi & dự báo độ sẵn sàng cho kỳ thi.** Tổng hợp `P(L)` các topic thành
  bức tranh tiến bộ theo thời gian thực, cho biết sinh viên đã sẵn sàng tới đâu và
  còn bao nhiêu chủ đề cần củng cố trước kỳ thi.
- **Vòng lặp khép kín.** Kết quả mini quiz ghi ngược lại vào BKT → cập nhật lộ
  trình ôn tập theo đúng tiến bộ thực tế, giúp sinh viên ôn khoa học, nhớ lâu và
  đạt kết quả tốt hơn với thời gian hợp lý.

Ngoài ra còn có **chatbot hỏi-đáp (RAG)** trả lời câu hỏi tự do dựa trên giáo
trình, và **module sinh đề thi** tạo câu hỏi trắc nghiệm theo môn/độ khó khi ngân
hàng đề không đủ.

## Target User

- **Primary:** Sinh viên đại học đang ôn tập/ôn thi, muốn ôn có trọng tâm, biết
  chính xác mình yếu chủ đề nào và được nhắc ôn lại đúng lúc thay vì học dồn phút
  chót. Phạm vi hiện tại tập trung vào 5 môn nền tảng ngành CNTT (Cấu trúc dữ liệu
  & Giải thuật, Cơ sở dữ liệu, Mạng máy tính, Hệ điều hành, Lập trình hướng đối
  tượng).
- **Secondary:** Giảng viên/trợ giảng muốn theo dõi mức độ thành thạo của lớp theo
  từng chủ đề, và sinh viên tự học cần nguồn quiz/flashcard/lý thuyết bám sát giáo
  trình.

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | React 19 + TypeScript + Vite + TailwindCSS + Recharts |
| Backend (API/Auth) | Node.js + Express 5 + MongoDB (Mongoose) + JWT |
| AI Service | FastAPI + Python 3.12 |
| AI / ML | BKT (Bayesian Knowledge Tracing), FSRS (spaced repetition), RAG |
| LLM & Retrieval | OpenAI (LLM + embeddings), Qdrant (vector DB), BM25, Cohere/Jina reranker |
| DevOps | Docker + Docker Compose + GitHub Actions |

## Kiến trúc tổng quan

```
┌──────────────┐      HTTP/JSON       ┌──────────────┐      HTTP/JSON       ┌────────────────────┐
│   frontend    │ ───────────────────▶ │   backend     │ ───────────────────▶ │     ai-service       │
│ React + Vite  │  auth, courses,      │ Express + JWT │  /api/v1/bkt ...     │ FastAPI (Python 3.12)│
│ (port 5173)   │  exams               │ (port 8000)   │                      │ (port 8001 → 8000)   │
└──────────────┘ ◀─────────────────── └──────────────┘ ◀─────────────────── └────────────────────┘
        │                                     │                                        │
        │                                     ▼                              ┌─────────┼─────────┐
        │                                MongoDB Atlas                       ▼         ▼         ▼
        └───────── gọi trực tiếp ai-service cho content/RAG ──────▶      BKT       FSRS     Content (RAG)
```

- **frontend** — UI cho sinh viên; gọi `backend` cho đăng nhập/khóa học/đề thi và
  gọi thẳng `ai-service` cho phần sinh nội dung/RAG.
- **backend** (Express + MongoDB) — xác thực (JWT), quản lý khóa học, câu hỏi,
  bài thi và lịch sử làm bài; là nơi lưu trạng thái người dùng.
- **ai-service** (FastAPI) — toàn bộ phần AI: BKT, FSRS, sinh nội dung & Q&A (RAG),
  sinh đề thi. Không có state của người dùng, nhận request và trả kết quả.

Luồng nghiệp vụ chính: **đánh giá đầu vào → BKT cập nhật P(L) theo topic → FSRS
lên lịch topic yếu → trang "Lộ trình ôn tập" → chọn topic → RAG sinh lý thuyết +
flashcard + mini quiz → làm quiz → BKT cập nhật lại → lặp lại.** Chi tiết trong
[`docs/bkt-fsrs-pipeline.md`](docs/bkt-fsrs-pipeline.md).

## Quick Start

Yêu cầu: **Docker + Docker Compose** và các API key cần cho ai-service
(OpenAI, Qdrant, Cohere).

### 1. Clone repo & chuẩn bị biến môi trường

```bash
git clone https://github.com/a20-ai-thuc-chien/A20-App-164.git C2-App-164
cd C2-App-164

# ai-service
cp ai-service/.env.example ai-service/.env    # điền OPENAI_API_KEY, QDRANT_URL, COHERE_API_KEY...

# backend — tạo backend/.env với các biến sau:
#   MONGODB_URL=mongodb+srv://<user>:<pass>@<cluster>/<db>
#   JWT_SECRET=<chuỗi bí mật>
#   AI_SERVICE_URL=http://ai-service:8000     # gọi qua tên service trong Docker
```

> Không cần tạo `.env` cho frontend: URL backend/ai-service được truyền lúc build
> qua `args` trong `docker-compose.yml`.

### 2. Build & chạy toàn bộ stack

Compose đã cấu hình sẵn network nội bộ, thứ tự khởi động và health check cho cả 3
service (frontend + backend + ai-service).

```bash
# Build & chạy (foreground)
docker compose up --build

# Chạy nền
docker compose up -d --build

# Xem log
docker compose logs -f

# Dừng
docker compose down
```

### 3. Truy cập

| Service | URL |
|---------|-----|
| Frontend | http://localhost:5173 |
| Backend API | http://localhost:8000 |
| AI Service (Swagger) | http://localhost:8001/docs |

> ⚠️ Trong Docker, `backend` gọi `ai-service` qua tên service (`http://ai-service:8000`),
> còn từ trình duyệt frontend gọi `ai-service` qua `http://localhost:8001`. Các giá
> trị này đã được set sẵn trong `docker-compose.yml` — không cần chỉnh tay.

## Project Structure

```
.
├── frontend/                # React + TypeScript + Vite — UI cho sinh viên
│   ├── src/
│   │   ├── pages/           # Dashboard, StudyPlan, Quiz, ExamHistory, Login...
│   │   ├── components/      # UI components
│   │   ├── api/             # gọi backend & ai-service
│   │   └── context/         # global state (auth...)
│   ├── nginx.conf           # serve bản build trong Docker
│   └── Dockerfile
├── backend/                 # Node.js + Express + MongoDB — auth, courses, exams
│   ├── controllers/         # user.controller.js, course.controller.js
│   ├── models/              # Mongoose schemas (user, exam, topic, userTopicState...)
│   ├── routers/             # user.route.js, course.route.js
│   ├── configs/             # database.config.js (kết nối MongoDB Atlas)
│   ├── index.js             # entry point (Express app)
│   └── Dockerfile
├── ai-service/              # FastAPI — BKT, FSRS, RAG content, exam generation
│   ├── src/
│   │   ├── api/             # bkt_router, fsrs_router, content_router, exam_router
│   │   ├── modules/         # bkt/ fsrs/ content/ exam/ (business logic)
│   │   ├── core/            # config.py, schemas.py
│   │   └── main.py          # app entry point
│   ├── tests/               # pytest
│   └── Dockerfile
├── docs/                    # Tài liệu kiến trúc & pipeline
├── eval/                    # Kết quả evaluation
├── scripts/                 # Hook log AI tool (yêu cầu khóa học, xem mục dưới)
├── presentation/            # Demo materials / pitch deck
├── docker-compose.yml       # Full stack (frontend + backend + ai-service)
├── .github/workflows/       # CI/CD
├── JOURNAL.md               # Nhật ký tuần
└── WORKLOG.md               # Quyết định kỹ thuật, phân công việc
```

## API Endpoints

Base URL local: **backend** `http://localhost:8000`, **ai-service**
`http://localhost:8001`. Backend xác thực bằng JWT lưu trong **cookie** (đăng nhập
xong cookie tự đính kèm các request sau).

### Backend — Express (port 8000)

#### Users — `/api/v1/users` (alias cũ: `/users`)

| Method | Path | Auth | Mô tả | Body / Params |
|--------|------|:----:|-------|---------------|
| POST | `/api/v1/users/register` | — | Đăng ký tài khoản mới | `{ email, password, name, ... }` |
| POST | `/api/v1/users/login` | — | Đăng nhập, set JWT vào cookie | `{ email, password }` |
| POST | `/api/v1/users/logout` | 🍪 | Đăng xuất, xóa cookie | — |
| PATCH | `/api/v1/users/profile` | 🍪 | Cập nhật hồ sơ người dùng | `{ name?, ... }` |

#### Courses & Exams — `/courses`

| Method | Path | Auth | Mô tả | Body / Params |
|--------|------|:----:|-------|---------------|
| GET | `/courses` | 🍪 | Danh sách môn học/khóa học | — |
| GET | `/courses/exams/:examId/questions` | 🍪 | Lấy câu hỏi của một bài thi | path `examId` |
| POST | `/courses/exams/:examId/submit` | 🍪 | Nộp bài thi, chấm điểm & lưu attempt | path `examId`, body `{ answers: [...] }` |
| GET | `/courses/exams/attempts/history` | 🍪 | Lịch sử các lần làm bài | — |
| GET | `/courses/exams/attempts/:attemptId` | 🍪 | Chi tiết một lần làm bài | path `attemptId` |

> 🍪 = cần cookie JWT hợp lệ (đã đăng nhập).

### AI Service — FastAPI (port 8001)

#### Hệ thống

| Method | Path | Mô tả |
|--------|------|-------|
| GET | `/health` | Health check → `{ "status": "ok", "service": "ai-service" }` |
| GET | `/docs` | Swagger UI (thử API trực tiếp) |
| GET | `/openapi.json` | OpenAPI schema |

#### BKT — Theo dõi kiến thức · `/api/v1/bkt`

| Method | Path | Mô tả | Params |
|--------|------|-------|--------|
| POST | `/api/v1/bkt/exam-attempts/{exam_attempt_id}/process` | Chạy BKT cho một bài đã nộp/hết giờ: đọc `answers`, cập nhật `P(L)` từng topic trong `user_topic_states`, trả về các topic vừa đổi | path `exam_attempt_id` |

#### FSRS — Lập lịch ôn tập · `/api/v1/fsrs`

| Method | Path | Mô tả | Body / Params |
|--------|------|-------|---------------|
| POST | `/api/v1/fsrs/review` | Cập nhật lịch ôn sau một lần review thật | `{ user_id, course_id, topic_id, rating, reviewed_at? }` |
| POST | `/api/v1/fsrs/initialize-from-bkt` | Khởi tạo lịch ôn gần/xa dựa trên `mastery_level` từ BKT | `{ user_id, course_id }` |
| GET | `/api/v1/fsrs/due-topics` | Danh sách topic đã tới hạn ôn | query `user_id` (bắt buộc), `course_id?`, `limit=20` |
| GET | `/api/v1/fsrs/study-plan/{student_id}` | Lộ trình ôn tập cá nhân hóa (scheduled vs optional) | path `student_id` |
| GET | `/api/v1/fsrs/course-progress/{student_id}` | Tiến độ hoàn thành từng môn (% topic đã chắc) cho dashboard | path `student_id` |

#### Content — Sinh nội dung & Q&A (RAG) · `/api/v1/content`

| Method | Path | Mô tả | Body |
|--------|------|-------|------|
| POST | `/api/v1/content/generate` | Sinh gói ôn tập cho 1 topic: lý thuyết (Markdown) + flashcard + mini quiz | `{ student_id="guest", topic_id }` |
| POST | `/api/v1/content/ask` | Chatbot hỏi-đáp theo giáo trình (**streaming** `text/plain`) | `{ question, student_id="guest", subject?, topic? }` |

Chi tiết schema request/response xem Swagger tại
[`http://localhost:8001/docs`](http://localhost:8001/docs) và
[`ai-service/README.md`](ai-service/README.md).

> ℹ️ Module **sinh đề thi** (`exam_router` — `POST /api/v1/exam/generate`) đã có
> code trong [`ai-service/src/api/exam_router.py`](ai-service/src/api/exam_router.py)
> nhưng **chưa được mount** trong [`ai-service/src/main.py`](ai-service/src/main.py),
> nên hiện chưa gọi được qua HTTP. Bỏ comment dòng `include_router` tương ứng để bật.

## Deliverables Checklist

- [x] Source Code (GitHub)
- [x] README.md
- [x] Architecture Diagram (`docs/architecture_diagram.md`)
- [x] AI Logs (auto-collected)
- [x] Live URL / Deploy
- [x] Video Demo
- [ ] Pitch Deck (`presentation/`)
- [x] Weekly Journal (`JOURNAL.md`)
- [x] Worklog (`WORKLOG.md`)
- [ ] Evaluation Evidence (`eval/results/`)

## Team

| Member | Role | Student ID |
|--------|------|-----------|
| Nguyễn Thành Đạt | AI DevOps Engineer | 2A202600831 |
| Nguyễn Trường Giang | Data Engineer | 2A202600792 |
| Đoàn Hải Phong | Software Engineer | 2A202600577 |

## License

MIT
