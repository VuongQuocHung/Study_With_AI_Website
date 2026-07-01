# backend — API & Auth của VPStudy

Dịch vụ API xây bằng **Node.js + Express 5**, dùng **MongoDB Atlas** (Mongoose) và
xác thực **JWT qua cookie**. Đây là tầng nghiệp vụ giữa frontend và ai-service:
quản lý người dùng, môn học, đề thi, và **chấm bài** — sau khi chấm sẽ gọi
ai-service (fire-and-forget) để chạy BKT/FSRS.

> ⚠️ File README cũ mô tả một service FastAPI + LangGraph — đó là **boilerplate
> sai**. Service thực tế là Express/MongoDB như tài liệu này.

## Vai trò trong kiến trúc

```
frontend ──▶ backend (Express :8000) ──▶ MongoDB Atlas
                    │                       (users, courses, topics, exams,
                    │                        questions, exam_attempts)
                    └── submitExam xong ──▶ ai-service :8001
                          POST /bkt/exam-attempts/{id}/process
                          POST /fsrs/initialize-from-bkt   (fire-and-forget)
```

Backend **ghi** `exam_attempts`; ai-service **đọc** attempt đó rồi cập nhật
`user_topic_states`. Frontend lấy lộ trình ôn tập/tiến độ bằng cách gọi thẳng
ai-service (không qua backend).

## Công nghệ

| Nhóm | Thư viện |
|------|----------|
| Web | Express 5 |
| DB | MongoDB + Mongoose |
| Auth | bcryptjs (hash mật khẩu), jsonwebtoken (JWT), cookie-parser |
| Khác | cors, dotenv, nodemon (dev) |

## Cấu trúc thư mục

```
backend/
├── index.js                    # Entry point: middleware, CORS, mount routers, listen(8000)
├── configs/
│   └── database.config.js      # connectDB() — kết nối Atlas, resolve SRV qua Google DNS
├── routers/
│   ├── user.route.js           # /users, /api/v1/users
│   └── course.route.js         # /courses
├── controllers/
│   ├── user.controller.js      # register, login, logout, updateProfile
│   └── course.controller.js    # getCourses, getExamQuestions, submitExam, exam history...
├── models/                     # Mongoose schemas (map tới collection MongoDB)
│   ├── user.model.js           # → users
│   ├── course.model.js         # → courses
│   ├── topic.model.js          # → topics (bkt_default_params)
│   ├── exam.model.js           # → exams
│   ├── question.model.js       # → questions
│   ├── examAttempt.model.js    # → exam_attempts
│   ├── userTopicState.model.js # → users_topic_states (⚠️ xem lưu ý bên dưới)
│   └── ...                     # enrollment, studySession, topicReviewEvent, questionAttempt
├── Dockerfile                  # node:22-alpine, chạy `node index.js`, EXPOSE 8000
└── package.json
```

## Data model (MongoDB — source of truth chung)

| Collection | Field chính |
|-----------|-------------|
| `users` | `_id` (dạng `sv_xxxx`), `email` (unique), `password` (bcrypt), `full_name`, `role` (student/teacher/admin), `is_active`, `timezone`, `last_login_at` |
| `courses` | `_id`, `name`, `owner_id`, `is_published` |
| `topics` | `_id`, `course_id`, `name`, `bkt_default_params` `{ p_init, p_transit, p_slip, p_guess }` |
| `exams` | `_id`, `course_id`, `name`, `type` (real/mock), `question_ids[]`, `topic_weights[]`, `time_limit_minutes` |
| `questions` | `_id`, `course_id`, `topic_ids[]`, `type`, `stem`, `options[] {id,text}`, `correct_option_ids[]`, `explanation`, `content_difficulty` |
| `exam_attempts` | `user_id`, `exam_id`, `course_id`, `attempt_number`, `status` (in_progress/submitted/timed_out), `score`, `correct_count`, `answers[]`, `started_at`, `submitted_at` |
| `user_topic_states` | `user_id`, `topic_id`, `course_id`, `bkt {...}`, `fsrs {...}`, `is_review_optional` — **do ai-service ghi** |

## API Endpoints

Backend xác thực bằng **JWT lưu trong cookie `token`** (set khi login, hết hạn
7 ngày). CORS bật `credentials` cho `http://localhost:5173` và domain deploy.

### Users — `/api/v1/users` (alias `/users`)

| Method | Path | Body | Mô tả |
|--------|------|------|-------|
| POST | `/register` | `{ email, password, full_name, role?, timezone? }` | Tạo user (`_id` = `sv_` + random), hash mật khẩu |
| POST | `/login` | `{ email, password }` | Kiểm tra, set cookie `token`, trả user (ẩn password) |
| POST | `/logout` | — | Xóa cookie `token` |
| PATCH | `/profile` | `{ full_name }` (+ `user_id` tạm thời) | Cập nhật hồ sơ |

### Courses & Exams — `/courses`

| Method | Path | Mô tả |
|--------|------|-------|
| GET | `/courses` | Danh sách môn học |
| GET | `/courses/exams/:examId/questions` | Câu hỏi của một đề (không lộ đáp án) |
| POST | `/courses/exams/:examId/submit` | Chấm bài, lưu `exam_attempt`, kích hoạt BKT/FSRS |
| GET | `/courses/exams/attempts/history` | Lịch sử làm bài |
| GET | `/courses/exams/attempts/:attemptId` | Chi tiết một lần làm bài |

Định dạng response: `{ code, message, data }` (users) hoặc JSON trực tiếp (exams).

### Luồng `submitExam` (quan trọng)

`POST /courses/exams/:examId/submit` với body `{ student_id, answers, duration_ms }`:

1. Lấy `exam` + toàn bộ `questions`, so `answers` với `correct_option_ids` → tính
   `score`, thống kê đúng/sai theo topic.
2. Lưu document vào `exam_attempts` (status `submitted`, kèm snapshot `answers`).
3. **Trả kết quả cho frontend ngay.**
4. **Fire-and-forget** (không chặn response): gọi
   `POST {AI_SERVICE_URL}/api/v1/bkt/exam-attempts/{attemptId}/process` → rồi
   `POST /api/v1/fsrs/initialize-from-bkt`. Lỗi AI chỉ log, không ảnh hưởng client.

Toàn bộ thao tác DB bọc trong `withRetry` để tự thử lại khi mạng chập chờn.

## Cấu hình `.env`

Tạo file `backend/.env`:

```bash
MONGODB_URL=mongodb+srv://<user>:<pass>@<cluster>/<db>
JWT_SECRET=<chuỗi bí mật ít nhất 32 ký tự>
AI_SERVICE_URL=http://localhost:8001      # Docker: http://ai-service:8000
```

> `database.config.js` tự resolve bản ghi SRV của `mongodb+srv://` qua Google DNS
> (8.8.8.8) rồi chuyển sang `mongodb://` chuẩn để tránh `ECONNRESET` ở một số mạng.

## Chạy

Khuyến nghị chạy cả stack bằng Docker Compose ở root (xem [`README.md`](../README.md)).
Chạy riêng backend để phát triển:

```bash
cd backend
npm install
# tạo backend/.env như trên
npm start        # nodemon index.js — http://localhost:8000
```

Kiểm tra sống: `GET http://localhost:8000/` → `"Trang chủ"`.

> Quy ước cổng dự án: **backend = 8000**, **ai-service = 8001**. Vì cả hai mặc định
> nghe 8000 khi chạy tay, hãy đảm bảo `AI_SERVICE_URL` trỏ đúng 8001.
