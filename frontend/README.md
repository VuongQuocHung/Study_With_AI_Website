# frontend — Giao diện VPStudy

Single-page app **React 19 + TypeScript + Vite**, TailwindCSS, Recharts. Giao diện
cho sinh viên: đăng nhập, làm bài đánh giá/đề thi, xem **lộ trình ôn tập** do
BKT/FSRS đề xuất, học bài/flashcard/quiz do AI sinh theo từng chủ đề, và chatbot
hỏi-đáp.

Điểm đặc biệt về kiến trúc: frontend gọi **hai service** trực tiếp —
**backend** (Express, auth + đề thi) và **ai-service** (FastAPI, RAG + lộ trình).

## Kết nối service

```
                 ┌────────────────────────── backend :8000 (VITE_BACKEND_URL)
frontend ────────┤   login/register, courses, exams, exam attempts, history
 (React :5173)   │
                 └────────────────────────── ai-service :8001 (VITE_API_BASE_URL)
                     content/generate, content/ask, fsrs/study-plan, fsrs/course-progress
```

- Auth dùng **JWT trong cookie** do backend set → mọi `fetch` gửi kèm
  `credentials: 'include'`.
- `student_id` hỗ trợ chế độ khách: `getOrCreateStudentId()` sinh và lưu ở
  `localStorage` (xem [`src/api/assessment.ts`](src/api/assessment.ts)).

## Công nghệ

| Nhóm | Thư viện |
|------|----------|
| Core | React 19, TypeScript, Vite 8 |
| Routing | react-router-dom 7 |
| UI | TailwindCSS 4, lucide-react (icon), Recharts (biểu đồ) |
| Markdown | react-markdown + remark-gfm (render nội dung LLM sinh) |
| Khác | date-fns |

## Cấu trúc thư mục

```
frontend/
├── src/
│   ├── main.tsx / App.tsx           # Bootstrap + định nghĩa Routes
│   ├── context/AuthContext.tsx      # State đăng nhập, useAuth(), bọc toàn app
│   ├── pages/
│   │   ├── LoginPage.tsx / RegisterPage.tsx   # Xác thực (gọi backend)
│   │   ├── HomePage.tsx             # Trang chủ
│   │   ├── SubjectListPage.tsx      # Chọn môn (dùng cho /quiz và /competency-map)
│   │   ├── QuizPage.tsx             # Làm bài (đánh giá năng lực / đề thi)
│   │   ├── ResultPage.tsx           # Kết quả + mastery theo topic
│   │   ├── StudyPlanPage.tsx        # Lộ trình ôn tập — fetch /fsrs/study-plan
│   │   ├── DashboardPage.tsx        # Tổng quan + tiến độ môn (/fsrs/course-progress)
│   │   ├── ExamHistoryPage.tsx      # Lịch sử làm bài (backend)
│   │   ├── SettingsPage.tsx
│   │   └── lesson/
│   │       ├── LessonPage.tsx       # Gọi /content/generate theo topic_id
│   │       ├── TheoryStep.tsx       # study_notes (Markdown)
│   │       ├── FlashcardStep.tsx    # Flashcard AI sinh
│   │       └── QuizStep.tsx         # Mini quiz AI sinh
│   ├── api/
│   │   ├── assessment.ts            # auth/exam (backend) + bkt/fsrs (ai-service)
│   │   └── content.ts               # /content/generate — cache theo sessionStorage
│   ├── components/
│   │   ├── layout/                  # Layout, Header, Sidebar, ChatbotWidget (/content/ask)
│   │   └── ui/                      # index.tsx (component chung), Markdown.tsx
│   └── data/                        # Types + map response API → shape hiển thị
├── nginx.conf                       # SPA fallback khi serve bản build (Docker)
├── Dockerfile                       # build Vite → serve bằng nginx:alpine (port 80)
└── vite.config.ts
```

## Routing

Tất cả route (trừ `/login`, `/register`) nằm sau `ProtectedRoute` → chưa đăng nhập
sẽ bị điều hướng về `/login`.

| Path | Trang |
|------|-------|
| `/login`, `/register` | Xác thực (công khai) |
| `/` | HomePage |
| `/quiz`, `/competency-map` | Chọn môn |
| `/quiz/:subjectId` | Làm bài |
| `/result/:subjectId` | Kết quả |
| `/study-plan` | Lộ trình ôn tập |
| `/dashboard` | Dashboard |
| `/lesson/:topicId` | Bài học AI sinh (theory → flashcard → quiz) |
| `/exam-history` | Lịch sử làm bài |
| `/settings` | Cài đặt |

## Tầng API — gọi tới đâu

| Hàm (`src/api/`) | Service | Endpoint |
|------------------|---------|----------|
| `fetchExamQuestions` | backend | `GET /courses/exams/:examId/questions` |
| `submitExam` | backend | `POST /courses/exams/:examId/submit` |
| `fetchExamHistory` / `fetchExamAttemptDetails` | backend | `GET /courses/exams/attempts/...` |
| `fetchStudyPlan` | ai-service | `GET /api/v1/fsrs/study-plan/:id` |
| `fetchCourseProgress` | ai-service | `GET /api/v1/fsrs/course-progress/:id` |
| `generateStudyPackage` (`content.ts`) | ai-service | `POST /api/v1/content/generate` |
| ChatbotWidget | ai-service | `POST /api/v1/content/ask` (streaming) |

> ⚠️ Một số hàm trong `assessment.ts` còn trỏ tới endpoint AI cũ
> (`/api/v1/assessment/*`, `/api/v1/bkt/update`, `/api/v1/bkt/dashboard/*`) —
> những route này **không còn tồn tại** ở ai-service hiện tại (chỉ còn
> `/bkt/exam-attempts/{id}/process`). Cần dọn hoặc trỏ lại trước khi dùng các màn
> hình phụ thuộc chúng.

## Cấu hình `.env`

| Biến | Mô tả | Mặc định |
|------|-------|---------|
| `VITE_API_BASE_URL` | Base URL **ai-service** | `http://localhost:8001` |
| `VITE_BACKEND_URL` | Base URL **backend** | `http://localhost:8000` |

Trong Docker, hai biến này được truyền lúc **build** qua `args` trong
`docker-compose.yml` (Vite nhúng vào bundle) — không cần file `.env`. Chạy dev
local mới cần `cp .env.example .env`.

## Chạy

Khuyến nghị chạy cả stack bằng Docker Compose ở root (xem [`README.md`](../README.md)).
Chạy riêng frontend để phát triển:

```bash
cd frontend
npm install
# tùy chọn: cp .env.example .env  (trỏ VITE_API_BASE_URL/VITE_BACKEND_URL đúng)
npm run dev       # http://localhost:5173 — cần backend :8000 và ai-service :8001

npm run build     # tsc -b && vite build → dist/
npm run lint
```

> Backend whitelist CORS `http://localhost:5173`. Nếu Vite tự đổi cổng (5174...),
> thêm origin mới vào `origin` trong [`backend/index.js`](../backend/index.js).
> Sinh nội dung (`/content/generate`) mất ~30–90s/lần nên `content.ts` cache theo
> `sessionStorage` để không sinh lại khi quay lại cùng một topic.