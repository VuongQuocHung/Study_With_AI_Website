# Frontend — AI Learning Platform

React + TypeScript + Vite. Giao diện cho sinh viên: làm bài đánh giá năng lực,
xem lộ trình ôn tập do BKT/FSRS đề xuất, học bài/flashcard/quiz do AI sinh theo
từng chủ đề, và chatbot hỏi-đáp. Backend tương ứng: [`../ai-service`](../ai-service).

## Cấu trúc chính

```
src/
├── pages/
│   ├── HomePage.tsx                # Trang chủ
│   ├── SubjectListPage.tsx         # Chọn môn để làm bài đánh giá năng lực
│   ├── QuizPage.tsx                # Làm bài đánh giá năng lực (50 câu/môn)
│   ├── ResultPage.tsx              # Kết quả sau khi nộp bài (mastery theo topic)
│   ├── StudyPlanPage.tsx           # Lộ trình ôn tập — fetch /fsrs/study-plan
│   ├── DashboardPage.tsx           # Tổng quan học tập + topic cần ôn (BKT)
│   └── lesson/
│       ├── LessonPage.tsx          # Gọi /content/generate sinh bài học theo topic_id
│       ├── TheoryStep.tsx          # Hiển thị study_notes (Markdown) do AI sinh
│       ├── FlashcardStep.tsx       # Flashcard AI sinh, lật thẻ + tự đánh giá
│       └── QuizStep.tsx            # Mini quiz AI sinh — nộp kết quả lại vào BKT
│
├── api/
│   ├── assessment.ts                # Gọi /assessment/*, /bkt/*, /fsrs/study-plan
│   └── content.ts                   # Gọi /content/generate (RAG), cache theo session
│
├── data/                             # Types + hàm chuyển response API → shape hiển thị
│   ├── quizData.ts, bktTopics.ts, resultData.ts, studyPlanData.ts, lessonData.ts
│
└── components/
    ├── layout/ChatbotWidget.tsx      # Chatbot Q&A (RAG), gọi /content/ask
    └── ui/Markdown.tsx               # Render Markdown do LLM sinh (chat & bài học)
```

## Cấu hình

```bash
cp .env.example .env
```

| Biến | Mô tả |
|---|---|
| `VITE_API_BASE_URL` | Base URL của `ai-service` (mặc định `http://localhost:8000`) |

`student_id` được tự sinh và lưu ở `localStorage` (xem `getOrCreateStudentId()`
trong `api/assessment.ts`) — chưa có hệ thống đăng nhập thật.

## Chạy dự án

```bash
npm install
npm run dev       # http://localhost:5173, cần ai-service chạy ở :8000
npm run build     # tsc -b && vite build
npm run lint
```

> Backend giới hạn CORS theo whitelist cổng cố định (5173-5175). Nếu Vite tự
> đổi sang cổng khác do chạy nhiều instance, sửa `ALLOWED_ORIGINS` trong
> `ai-service/src/core/config.py`.

## Lưu ý khi phát triển tiếp

- Các trang `lesson/*` và `StudyPlanPage` gọi LLM ở backend (`/content/generate`
  mất ~30-90s/lần vì sinh cả content + flashcard + quiz) — có cache theo
  `sessionStorage` (`api/content.ts`) để không sinh lại khi quay lại 1 topic.
- `components/ui/Markdown.tsx` có 2 variant (`chat`, `article`) — dùng chung
  giữa chatbot và bài học, sửa style ở một nơi cho cả hai.
