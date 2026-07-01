# API Documentation — VPStudy

Tài liệu API của hệ thống **VPStudy**, cập nhật theo kiến trúc hiện tại (3 service
chạy trong `docker-compose.yml`). Bảng dạng CSV: [`api_sheet.csv`](api_sheet.csv).

Hệ thống gồm **2 service có API đang chạy**:

| Service | Cổng | Vai trò |
|---------|------|---------|
| **backend** (Node.js + Express) | `8000` | Auth (JWT/cookie), courses, exams, chấm bài |
| **ai-service** (FastAPI) | `8001` | BKT, FSRS, Content/RAG |

> ℹ️ Frontend gọi **cả hai** service trực tiếp: backend cho auth/đề thi, ai-service
> cho lộ trình ôn tập & sinh nội dung. Xem [`../../README.md`](../../README.md).

## Chú thích trạng thái (Active)

| Ký hiệu | Nghĩa |
|---------|-------|
| ✅ **Active** | Đang hoạt động, được mount/route trong code hiện tại |
| ❌ **Inactive** | Không hoạt động: đã gỡ, đổi tên, chưa mount, hoặc là boilerplate không deploy |

## Quy ước chung

- **Định dạng**: `application/json` cho request/response (trừ `/content/ask` trả
  **streaming** `text/plain`).
- **Xác thực (backend)**: đăng nhập set **JWT vào cookie `token`** (hết hạn 7 ngày);
  request sau gửi kèm `credentials: 'include'`. CORS whitelist `http://localhost:5173`.
- **`student_id` / `user_id`**: định danh sinh viên dạng `sv_xxxx`. Với chế độ khách,
  frontend tự sinh và lưu ở `localStorage`.
- **Nguồn dữ liệu**: MongoDB Atlas là source of truth. Backend ghi `exam_attempts`;
  ai-service đọc và cập nhật `user_topic_states` (nhánh `bkt` + `fsrs`).

## Bảng tổng hợp nhanh

### ✅ Active

| Service | Method | Endpoint |
|---------|--------|----------|
| Backend Auth | POST | `/api/v1/users/register` (alias `/users/register`) |
| Backend Auth | POST | `/api/v1/users/login` |
| Backend Auth | POST | `/api/v1/users/logout` |
| Backend Auth | PATCH | `/api/v1/users/profile` |
| Backend Course | GET | `/courses` |
| Backend Course | GET | `/courses/exams/:examId/questions` |
| Backend Course | POST | `/courses/exams/:examId/submit` |
| Backend Course | GET | `/courses/exams/attempts/history` |
| Backend Course | GET | `/courses/exams/attempts/:attemptId` |
| ai-service | GET | `/health` |
| ai-service BKT | POST | `/api/v1/bkt/exam-attempts/{exam_attempt_id}/process` |
| ai-service FSRS | POST | `/api/v1/fsrs/review` |
| ai-service FSRS | POST | `/api/v1/fsrs/initialize-from-bkt` |
| ai-service FSRS | GET | `/api/v1/fsrs/due-topics` |
| ai-service FSRS | GET | `/api/v1/fsrs/study-plan/{student_id}` |
| ai-service FSRS | GET | `/api/v1/fsrs/course-progress/{student_id}` |
| ai-service Content | POST | `/api/v1/content/generate` |
| ai-service Content | POST | `/api/v1/content/ask` |

### ❌ Inactive

| Service | Method | Endpoint | Lý do |
|---------|--------|----------|-------|
| ai-service Exam | POST | `/api/v1/exam/generate` | Có code nhưng chưa `include_router` trong `main.py` |
| ai-service Assessment | GET | `/api/v1/assessment/subjects` | Đã gỡ (không còn assessment_router) |
| ai-service Assessment | GET | `/api/v1/assessment/{subject}` | Đã gỡ |
| ai-service Assessment | POST | `/api/v1/assessment/submit` | Đã gỡ — chấm điểm chuyển sang backend |
| ai-service BKT | POST | `/api/v1/bkt/update` | Thay bằng `/bkt/exam-attempts/{id}/process` |
| ai-service BKT | GET | `/api/v1/bkt/dashboard/{student_id}` | Đã gỡ |
| ai-service BKT | GET | `/api/v1/bkt/predict/{student_id}/{skill_id}` | Đã gỡ |
| ai-service FSRS | GET | `/api/v1/fsrs/due-cards` | Đổi tên thành `/fsrs/due-topics` |
| LangGraph Agent (root `src/`) | GET | `/health` | Boilerplate, không nằm trong docker-compose |
| LangGraph Agent (root `src/`) | POST | `/api/v1/chat` | Boilerplate, không deploy |
| LangGraph Agent (root `src/`) | GET | `/api/v1/status` | Boilerplate, không deploy |

---

# 1. Backend — Express (`:8000`)

Base URL local: `http://localhost:8000`. User routes mount tại **cả** `/users` và
`/api/v1/users`; course routes tại `/courses`.

## 1.1. Auth

### ✅ POST `/api/v1/users/register`
Tạo tài khoản mới. `_id` sinh dạng `sv_` + chuỗi ngẫu nhiên; mật khẩu hash bằng bcrypt.

Request:
```json
{ "email": "sv1@vinuni.edu.vn", "password": "matkhau123", "full_name": "Nguyễn Văn A", "role": "student", "timezone": "Asia/Ho_Chi_Minh" }
```
Response `201`:
```json
{ "code": 201, "message": "Đăng ký tài khoản thành công!", "data": { "_id": "sv_9f2a4b8c", "email": "sv1@vinuni.edu.vn", "full_name": "Nguyễn Văn A", "role": "student", "is_active": true } }
```

### ✅ POST `/api/v1/users/login`
Xác thực; set cookie `token` (JWT, 7 ngày) và trả về trong body.

Request: `{ "email": "...", "password": "..." }`
Response `200`: `{ "code": 200, "message": "Đăng nhập thành công!", "token": "eyJ...", "data": { ... } }`

### ✅ POST `/api/v1/users/logout`
Xóa cookie `token`. Response `200`: `{ "code": 200, "message": "Đăng xuất thành công!" }`

### ✅ PATCH `/api/v1/users/profile`
Cập nhật hồ sơ. Request: `{ "full_name": "..." }`. Response `200`: `{ "code": 200, "message": "...", "data": { ... } }`

## 1.2. Courses & Exams

### ✅ GET `/courses`
Danh sách môn học kèm topics và exams (đã format cho frontend: `icon`, `color`, `duration`...).

### ✅ GET `/courses/exams/:examId/questions`
Câu hỏi của một đề (ẩn đáp án). Response:
```json
{ "subject": "Thi cuối kỳ - CTDL&GT", "duration": 90, "questions": [ { "id": "q_01", "question": "...", "options": { "A": "...", "B": "..." }, "difficulty": "easy", "topics": ["array1d"] } ] }
```

### ✅ POST `/courses/exams/:examId/submit`
Chấm bài phía server (so với `correct_option_ids` trong MongoDB), lưu `exam_attempts`,
trả kết quả cho client, rồi **fire-and-forget** gọi ai-service:
`POST /api/v1/bkt/exam-attempts/{attemptId}/process` → `POST /api/v1/fsrs/initialize-from-bkt`.

Request:
```json
{ "student_id": "sv_9f2a4b8c", "answers": [ { "question_id": "q_01", "selected": "A" } ], "duration_ms": 120000 }
```
Response `200`:
```json
{ "student_id": "sv_9f2a4b8c", "subject": "Thi cuối kỳ - CTDL&GT", "score": 1.0,
  "results": [ { "question_id": "q_01", "topics": ["array1d"], "is_correct": true, "correct_answer": "A", "explanation": "..." } ],
  "updated_skills": [ { "skill_id": "array1d", "p_mastery": 1.0, "level": "Thành thạo", "is_mastered": true, "attempts": 1, "accuracy": 1.0 } ],
  "weak_skills": [] }
```
> ⚠️ `updated_skills` trong response này là thống kê nhanh theo accuracy *do backend
> tự tính*, KHÁC với `p_know` do BKT (ai-service) cập nhật bất đồng bộ vào
> `user_topic_states` ngay sau đó.

### ✅ GET `/courses/exams/attempts/history`
Query `student_id`. Trả danh sách lượt làm bài (đã map tên môn/đề).
```json
[ { "id": "...", "examId": "...", "examName": "...", "courseName": "...", "attemptNumber": 1, "status": "submitted", "score": 0.9, "totalQuestions": 50, "correctCount": 45, "accuracy": 0.9, "submittedAt": "...", "durationMs": 120000 } ]
```

### ✅ GET `/courses/exams/attempts/:attemptId`
Chi tiết một lần làm bài (bao gồm `answers` từng câu).

---

# 2. ai-service — FastAPI (`:8001`)

Base URL local: `http://localhost:8001`. Swagger: `/docs`.

## 2.1. Common

### ✅ GET `/health`
`{ "status": "ok", "service": "ai-service" }`

## 2.2. BKT

### ✅ POST `/api/v1/bkt/exam-attempts/{exam_attempt_id}/process`
Đọc `exam_attempts` (chỉ status `submitted`/`timed_out`), chạy Bayesian update
`p_know` cho từng topic, upsert vào `user_topic_states.bkt`. Câu bỏ trống tính như sai.

Response:
```json
{ "exam_attempt_id": "...", "user_id": "sv_9f2a4b8c", "course_id": "dsa",
  "updated_topics": [ { "topic_id": "array1d", "previous_p_know": 0.2, "p_know": 0.34, "mastery_level": "weak", "num_observations": 3, "correct_observations": 1, "incorrect_observations": 2, "skipped_observations": 0, "is_review_optional": false } ] }
```
Ngưỡng `mastery_level`: `weak` <0.4 · `average` 0.4–0.6 · `good` 0.6–0.75 · `very_good` 0.75–0.9 · `excellent` ≥0.9.

## 2.3. FSRS

### ✅ POST `/api/v1/fsrs/review`
Cập nhật state sau một lần ôn thật. `rating`: 1=again, 2=hard, 3=good, 4=easy.

Request: `{ "user_id": "...", "course_id": "...", "topic_id": "...", "rating": 3, "reviewed_at": null }`
Response (`FSRSTopicSchedule`): `{ "user_id": "...", "course_id": "...", "topic_id": "...", "state": "review", "difficulty": 5.1, "stability": 2.9, "retrievability": 0.9, "reps": 1, "lapses": 0, "scheduled_days": 3, "due_at": "..." }`

### ✅ POST `/api/v1/fsrs/initialize-from-bkt`
Khởi tạo lịch ôn cho các topic dựa trên `mastery_level` hiện có. Thường được backend
gọi ngay sau bước BKT process.

Request: `{ "user_id": "...", "course_id": "..." }`
Response: `{ "user_id": "...", "course_id": "...", "initialized_topics": [ { ...FSRSTopicSchedule } ] }`

### ✅ GET `/api/v1/fsrs/due-topics`
Query: `user_id` (bắt buộc), `course_id` (tùy chọn), `limit` (mặc định 20).
Response: `{ "user_id": "...", "course_id": null, "due_topics": [ { ...FSRSTopicSchedule } ], "total": 1 }`

### ✅ GET `/api/v1/fsrs/study-plan/{student_id}`
Lộ trình ôn tập cá nhân hóa (gộp mọi môn của sinh viên):
- `scheduled`: topic `weak/average/good` — cần ôn, sắp theo `p_mastery` thấp nhất trước.
- `optional`: topic `very_good/excellent` — đã chắc; `is_stale=true` nếu >60 ngày chưa ôn.

Response:
```json
{ "student_id": "sv_9f2a4b8c", "subject": null,
  "scheduled": [ { "skill_id": "sql_join", "skill_name": "SQL Join", "subject": "dbms", "subject_name": "Cơ sở dữ liệu", "subject_icon": "🗄️", "subject_color": "primary", "level": "Yếu", "p_mastery": 0.28, "next_review": "...", "interval_days": 1, "stability": 0.4, "difficulty": 6.8 } ],
  "optional": [ { "skill_id": "sql_basic", "skill_name": "SQL cơ bản", "level": "Thành thạo", "p_mastery": 0.92, "last_reviewed_at": "...", "is_stale": false } ],
  "generated_at": "..." }
```

### ✅ GET `/api/v1/fsrs/course-progress/{student_id}`
% topic đã chắc (`very_good`/`excellent`) theo từng môn, dùng cho dashboard.
```json
{ "student_id": "sv_9f2a4b8c", "courses": [ { "course_id": "dsa", "name": "CTDL & Giải thuật", "icon": "🌳", "mastered_count": 3, "total_count": 8, "progress": 38 } ] }
```

## 2.4. Content / RAG

### ✅ POST `/api/v1/content/generate`
Sinh gói ôn tập cho một `topic_id` (resolve sang `topics.name` rồi retrieve giáo
trình + LLM). ⏱️ ~30–90s/lần → client nên cache theo session.

Request: `{ "student_id": "sv_9f2a4b8c", "topic_id": "sql_join" }`
Response (`StudyPackage`): `{ "study_notes": "# ...markdown...", "flashcards": [ { "front": "...", "back": "...", "tag": "DBMS" } ], "quiz": { "id": "...", "topic": "SQL Join", "questions": [ { "text": "...", "options": ["...","...","...","..."], "correct_index": 0, "topic": "SQL Join", "bloom_level": "remember", "explanation": "..." } ] }, "spaced_repetition_plan": [] }`

### ✅ POST `/api/v1/content/ask`
Chatbot RAG. **Trả về STREAMING** `text/plain; charset=utf-8` (token-by-token), KHÔNG
phải JSON — client phải đọc theo stream.

Request: `{ "question": "Phân biệt INNER JOIN và OUTER JOIN?", "student_id": "sv_9f2a4b8c", "subject": null, "topic": null }`

---

# 3. Endpoint đã ngừng / chưa kích hoạt (❌ Inactive)

Giữ lại để tham chiếu lịch sử và biết đường di trú. **Không gọi các endpoint này.**

## 3.1. ai-service

| Method | Endpoint | Trạng thái & thay thế |
|--------|----------|-----------------------|
| POST | `/api/v1/exam/generate` | Có code ([`exam_router.py`](../../ai-service/src/api/exam_router.py)) nhưng **chưa mount** trong [`main.py`](../../ai-service/src/main.py). Bỏ comment `include_router` để bật. |
| GET | `/api/v1/assessment/subjects` | Đã gỡ. Danh sách môn nay lấy từ backend `GET /courses`. |
| GET | `/api/v1/assessment/{subject}` | Đã gỡ. Đề lấy từ backend `GET /courses/exams/:examId/questions`. |
| POST | `/api/v1/assessment/submit` | Đã gỡ. Chấm bài → backend `POST /courses/exams/:examId/submit`, cập nhật năng lực → BKT process. |
| POST | `/api/v1/bkt/update` | Thay bằng `POST /api/v1/bkt/exam-attempts/{id}/process`. |
| GET | `/api/v1/bkt/dashboard/{student_id}` | Đã gỡ. Tiến độ nay lấy từ `GET /api/v1/fsrs/course-progress/{student_id}`. |
| GET | `/api/v1/bkt/predict/{student_id}/{skill_id}` | Đã gỡ. |
| GET | `/api/v1/fsrs/due-cards` | Đổi tên → `GET /api/v1/fsrs/due-topics` (state theo topic, không theo card). |

## 3.2. LangGraph Agent (root `src/`)

Service FastAPI mẫu ở thư mục gốc `src/` (`/health`, `/api/v1/chat`, `/api/v1/status`).
**Không nằm trong `docker-compose.yml`** nên không được deploy/chạy — chỉ là boilerplate
còn sót từ template khởi tạo dự án. Có thể xóa nếu không dùng.

---

> ⚠️ **Cảnh báo cho frontend:** một số hàm trong `frontend/src/api/assessment.ts`
> vẫn trỏ tới các endpoint AI đã ngừng (`/api/v1/assessment/*`, `/api/v1/bkt/update`,
> `/api/v1/bkt/dashboard/*`). Cần dọn hoặc trỏ lại trước khi dùng màn hình phụ thuộc.
