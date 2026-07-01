# Kiến trúc hệ thống — VPStudy

Tài liệu mô tả kiến trúc tổng thể của **VPStudy** (Vin Practice Study): 3 service
độc lập (`frontend`, `backend`, `ai-service`) + MongoDB Atlas + các dịch vụ AI bên
ngoài, cùng luồng dữ liệu xuyên suốt một vòng học tập của sinh viên.

Diagram (Mermaid) tách riêng ở [`architecture_diagram.md`](architecture_diagram.md).
Tài liệu liên quan:
- [`bkt-fsrs-pipeline.md`](bkt-fsrs-pipeline.md) — logic BKT↔FSRS (công thức, ngưỡng, case).
- [`api/api.md`](api/api.md) — đặc tả API đầy đủ (kèm cột active/inactive).
- [`../README.md`](../README.md) — tổng quan & Quick Start.

---

## 1. Tổng quan

VPStudy là nền tảng **AI ôn tập thích nghi**: đo mức nắm vững theo từng chủ đề,
lập lịch ôn theo lặp lại ngắt quãng, và sinh học liệu cá nhân hóa từ giáo trình.

Kiến trúc **3-tier tách service**, giao tiếp thuần qua HTTP/JSON:

| Service | Công nghệ | Cổng | Trách nhiệm |
|---------|-----------|------|-------------|
| **frontend** | React 19 + TypeScript + Vite, nginx | 5173 | UI cho sinh viên; gọi cả backend lẫn ai-service |
| **backend** | Node.js + Express 5 + Mongoose | 8000 | Auth (JWT/cookie), courses, exams, chấm bài |
| **ai-service** | FastAPI (Python 3.12) + PyMongo | 8001 | BKT, FSRS, Content/RAG |

**MongoDB Atlas** là *source of truth* dùng chung. Không có message queue; hai
service backend/ai-service chỉ nối nhau qua một lời gọi *fire-and-forget* sau khi
chấm bài (xem §5).

---

## 2. frontend (React)

- **Mục đích:** giao diện sinh viên — đăng nhập, làm bài/đề thi, xem lộ trình ôn
  tập, học bài (lý thuyết → flashcard → mini quiz), chatbot hỏi-đáp.
- **State/Auth:** `context/AuthContext` giữ trạng thái đăng nhập; `ProtectedRoute`
  chặn mọi route (trừ `/login`, `/register`). JWT nằm trong cookie do backend set →
  mọi `fetch` gửi kèm `credentials: 'include'`.
- **Tầng API** (`src/api/`): `assessment.ts` (auth/đề thi → backend; bkt/fsrs →
  ai-service), `content.ts` (sinh nội dung RAG, cache theo `sessionStorage`).
- **Cấu hình:** `VITE_API_BASE_URL` (ai-service), `VITE_BACKEND_URL` (backend) —
  nhúng lúc build. Chi tiết trong [`../frontend/README.md`](../frontend/README.md).

## 3. backend (Express)

- **Mục đích:** tầng nghiệp vụ + xác thực; chủ sở hữu dữ liệu người dùng và bài thi.
- **API:** RESTful. Users tại `/users` và `/api/v1/users`; courses tại `/courses`.
- **Auth:** đăng nhập tạo JWT (hết hạn 7 ngày), lưu trong cookie `token`; mật khẩu
  hash bằng bcrypt. CORS whitelist `http://localhost:5173` + domain deploy, bật
  `credentials`.
- **DB:** Mongoose. `configs/database.config.js` tự resolve SRV của `mongodb+srv://`
  qua Google DNS để tránh `ECONNRESET`.
- **Vai trò then chốt:** chấm bài và **ghi `exam_attempts`**, sau đó kích hoạt AI
  (§5). Chi tiết trong [`../backend/README.md`](../backend/README.md).

## 4. ai-service (FastAPI)

Chứa toàn bộ AI, **không giữ state riêng** (đọc/ghi thẳng MongoDB). Ba module:

- **`modules/bkt`** — Bayesian Knowledge Tracing. `model.py` giữ công thức thuần
  (`update_p_know`, `mastery_level_for`); `tracker.py` (`BKTAttemptProcessor`) đọc
  một `exam_attempt` rồi cập nhật `p_know`/`mastery_level` từng topic vào
  `user_topic_states.bkt`; `repository.py` gom mọi truy cập Mongo.
- **`modules/fsrs`** — Free Spaced Repetition Scheduler. `scheduler.py` là thuật
  toán thuần; `service.py` (`FSRSService`) cung cấp review / initialize-from-bkt /
  due-topics / study-plan / course-progress; ghi vào `user_topic_states.fsrs`.
- **`modules/content`** — RAG. `rag_engine.py` là facade: `create_study_package()`
  và `answer_stream()`. Pipeline: ingestion (docling → chunk → embed → Qdrant/BM25)
  → retrieval (hybrid + RRF + rerank + compress) → generation (OpenAI).

Nguyên tắc: **router → service/module → repository**; phần toán học không phụ thuộc
FastAPI/Mongo nên test độc lập được. Chi tiết trong
[`../ai-service/README.md`](../ai-service/README.md).

---

## 5. Luồng dữ liệu — vòng học tập khép kín

1. **Đăng nhập** — frontend → `POST /api/v1/users/login` (backend) → set cookie JWT.
2. **Làm bài** — frontend lấy đề `GET /courses/exams/:id/questions`, nộp
   `POST /courses/exams/:id/submit` (backend).
3. **Chấm điểm** — backend so đáp án, lưu `exam_attempts`, trả kết quả cho frontend
   **ngay** (không chờ AI).
4. **Kích hoạt AI (fire-and-forget)** — backend gọi tuần tự:
   `POST /api/v1/bkt/exam-attempts/{id}/process` (cập nhật `user_topic_states.bkt`)
   → `POST /api/v1/fsrs/initialize-from-bkt` (cập nhật `.fsrs`). Lỗi AI chỉ log.
5. **Lộ trình & tiến độ** — frontend gọi thẳng ai-service:
   `GET /api/v1/fsrs/study-plan/{id}` (scheduled + optional) và
   `GET /api/v1/fsrs/course-progress/{id}`.
6. **Học liệu cá nhân hóa** — chọn topic yếu → `POST /api/v1/content/generate`
   (RAG sinh lý thuyết + flashcard + quiz, ~30–90s, cache session).
7. **Chatbot** — `POST /api/v1/content/ask` (streaming `text/plain`), độc lập
   với vòng trên.
8. **Khép vòng** — lần làm bài kế tiếp tạo `exam_attempt` mới → BKT cập nhật lại
   `p_know` → FSRS đổi lịch → lộ trình phản ánh tiến bộ thật.

> ⚠️ Mini quiz trong bài học hiện **chưa** có đường feedback riêng vào BKT
> (endpoint `/api/v1/bkt/update` đã ngừng). BKT chỉ cập nhật qua `exam_attempts`.
> Xem cảnh báo ở [`api/api.md`](api/api.md).

---

## 6. Lưu trữ dữ liệu

**MongoDB Atlas** — source of truth, các collection chính:

| Collection | Chủ ghi | Nội dung |
|-----------|---------|----------|
| `users` | backend | tài khoản (`_id` = `sv_xxxx`), email, bcrypt password, role |
| `courses` / `topics` | seed | môn học; topic kèm `bkt_default_params` |
| `exams` / `questions` | seed | đề thi (`question_ids`) và câu hỏi (`correct_option_ids`) |
| `exam_attempts` | backend | bài làm đã chấm + snapshot `answers` |
| `user_topic_states` | **ai-service** | state `bkt` (p_know, mastery_level) + `fsrs` (stability, due_at) mỗi user-topic |

**Ngoài Mongo:** Qdrant Cloud (embedding giáo trình), BM25 index + StudentProfile
(file trong `ai-service/data/`, mount volume trong Docker).

> ⚠️ **Nợ kỹ thuật:** model `backend/models/userTopicState.model.js` khai báo
> collection `users_topic_states`, nhưng ai-service dùng `user_topic_states`. Hiện
> vô hại (model đó không được import), nhưng cần khớp tên nếu backend cần đọc state.

---

## 7. Tech stack

| Layer | Công nghệ |
|-------|-----------|
| Frontend | React 19, TypeScript, Vite 8, TailwindCSS 4, react-router-dom 7, Recharts, react-markdown |
| Backend | Node.js, Express 5, Mongoose, bcryptjs, jsonwebtoken, cookie-parser |
| AI Service | FastAPI, Pydantic v2, Uvicorn, PyMongo |
| LLM | OpenAI `gpt-4o-mini` — chat + embeddings |
| Vector DB | Qdrant Cloud (cosine) |
| Sparse retrieval | BM25 (`rank-bm25`) |
| Reranker | Cohere `rerank-multilingual-v3.0` / Jina reranker |
| Spaced repetition | FSRS (tự cài) |
| Document loader | docling (PDF/DOCX/HTML → Markdown) |
| Database | MongoDB Atlas |
| DevOps | Docker, Docker Compose, GitHub Actions |

---

## 8. Triển khai

`docker-compose.yml` chạy 3 container trong network `c2-network`:

- **c2-frontend** — build Vite → nginx serve (`:5173→80`), SPA fallback qua
  `nginx.conf`. `depends_on` backend (started) + ai-service (healthy).
- **c2-backend** — `node index.js` (`:8000`), `env_file: backend/.env`,
  `depends_on` ai-service (healthy).
- **c2-ai-service** — uvicorn (`:8001→8000`), `env_file: ai-service/.env`, mount
  volume `./ai-service/data`.

Trong Docker, backend gọi ai-service qua tên service `http://ai-service:8000`; từ
trình duyệt gọi ai-service qua `http://localhost:8001`.

---

## 9. Bảo mật

- API key & secret trong `.env` (không commit): `MONGODB_URL`, `JWT_SECRET`,
  `OPENAI_API_KEY`, `QDRANT_API_KEY`, `COHERE_API_KEY`.
- Mật khẩu hash bcrypt; JWT `httpOnly` cookie.
- CORS giới hạn theo whitelist origin, bật `credentials`.
- Validate input bằng Pydantic (ai-service) và kiểm tra thủ công (backend).
- ⚠️ Backend hiện **chưa có middleware xác thực JWT** trên các route bảo vệ
  (`updateProfile` tạm lấy `user_id` từ body) — cần bổ sung trước production.

---

## 10. Quyết định thiết kế

| Quyết định | Lựa chọn | Lý do |
|-----------|----------|-------|
| Tách AI khỏi backend | ai-service riêng (FastAPI) | Python hệ sinh thái ML/LLM; scale & deploy độc lập |
| Backend nghiệp vụ | Express + MongoDB | Team quen JS; schema linh hoạt cho nội dung học |
| Source of truth | MongoDB Atlas dùng chung | Tránh đồng bộ state; hai service đọc/ghi cùng collection |
| Chấm bài → AI | fire-and-forget | Trả kết quả cho sinh viên ngay, không chờ BKT/FSRS |
| Spaced repetition | FSRS tự cài | Kiểm soát tham số, không phụ thuộc thư viện ngoài |
| Retrieval | Hybrid + rerank | Tăng độ liên quan cho giáo trình tiếng Việt |

---

## 11. Giới hạn đã biết

- Mini quiz chưa feedback vào BKT (endpoint cũ đã ngừng) — vòng lặp hiện dựa vào
  đề thi.
- Chưa có middleware auth JWT ở backend cho route bảo vệ.
- Lệch tên collection `users_topic_states` vs `user_topic_states` (§6).
- `exam_router` (sinh đề thi) chưa được mount trong ai-service.
- Boilerplate LangGraph ở root `src/` không dùng, không deploy — nên dọn.
