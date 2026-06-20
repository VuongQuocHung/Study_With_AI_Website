# Kiến trúc hệ thống — AI Learning Platform

Tài liệu này mô tả kiến trúc tổng thể của dự án (2 service độc lập:
`frontend` + `ai-service`), các thành phần bên trong từng service, và luồng
dữ liệu xuyên suốt một vòng học tập của sinh viên. Các diagram dùng cú pháp
[Mermaid](https://mermaid.js.org/) — GitHub/GitLab render trực tiếp khi xem
file này trên web.

Tài liệu liên quan:
- [`bkt-fsrs-pipeline.md`](bkt-fsrs-pipeline.md) — đi sâu vào logic BKT↔FSRS
  (công thức, ngưỡng phân loại, các case cụ thể) mà diagram ở đây chỉ tóm tắt.
- [`../README.md`](../README.md) — tổng quan dự án, Quick Start.

## 1. System Context — Tổng quan hệ thống

```mermaid
flowchart LR
    SV(["👤 Sinh viên"])

    subgraph Client["Trình duyệt"]
        FE["Frontend<br/>React + TypeScript + Vite<br/>:5173"]
    end

    subgraph Server["Server"]
        BE["ai-service<br/>FastAPI (Python 3.12)<br/>:8000"]
    end

    subgraph External["Dịch vụ ngoài"]
        OpenAI["OpenAI API<br/>LLM (gpt-4o-mini) + Embeddings"]
        Qdrant["Qdrant Cloud<br/>Vector DB"]
        Rerank["Cohere / Jina<br/>Reranker"]
    end

    SV --> FE
    FE <-->|"REST JSON<br/>/api/v1/..."| BE
    BE --> OpenAI
    BE --> Qdrant
    BE --> Rerank
```

`frontend` và `ai-service` là hai codebase/process độc lập, không share code,
giao tiếp thuần qua HTTP. Không có message queue, không có service thứ ba ở
giữa — kiến trúc đơn giản 2 tier cho quy mô dự án hiện tại.

## 2. Backend — Router & Module

```mermaid
flowchart TB
    subgraph Routers["src/api — FastAPI routers"]
        AR["assessment_router<br/>/api/v1/assessment"]
        BR["bkt_router<br/>/api/v1/bkt"]
        FR["fsrs_router<br/>/api/v1/fsrs"]
        CR["content_router<br/>/api/v1/content"]
        ER["exam_router<br/>/api/v1/exam"]
    end

    subgraph BKTMod["modules/bkt"]
        BKTModel["model.py<br/>BKTModel — Bayesian update"]
        BKTTracker["tracker.py<br/>StudentTracker"]
        BKTReg["registry.py<br/>in-memory store theo student_id"]
        BKTTopics[["bkt_topics.json<br/>taxonomy + tham số/topic"]]
        BKTLabels["topic_labels.py<br/>topic_id → tên hiển thị"]
    end

    subgraph FSRSMod["modules/fsrs"]
        FSRSSched["scheduler.py<br/>FSRS v4"]
        FSRSBridge["bkt_bridge.py<br/>sync_reviewed_skills()<br/>build_study_plan()"]
        FSRSReg["registry.py<br/>in-memory Card theo student_id"]
    end

    subgraph ContentMod["modules/content (RAG)"]
        RAGEngine["rag_engine.py<br/>answer() / create_study_package()"]
        Retrieval["retrieval/<br/>hybrid search + rerank"]
        Generation["generation/<br/>OpenAI client + prompts"]
        Output["output/<br/>quiz + flashcard generator"]
    end

    subgraph ExamMod["modules/exam"]
        ExamGen["generator.py"]
        QBank["question_bank.py<br/>đọc assessment_bank.json"]
    end

    AR --> BKTTracker
    AR --> BKTReg
    AR --> QBank
    AR --> FSRSBridge

    BR --> BKTReg
    BR --> FSRSBridge

    FR --> FSRSBridge
    FR --> FSRSReg
    FR --> BKTReg

    CR --> RAGEngine
    RAGEngine --> Retrieval
    RAGEngine --> Generation
    RAGEngine --> Output
    CR --> BKTLabels

    ER --> ExamGen

    BKTTracker --> BKTModel
    BKTTracker --> BKTTopics
    FSRSBridge -.đọc mastery.-> BKTTracker
    FSRSBridge --> FSRSSched
```

Ghi chú:
- `assessment_router` là router "tổng hợp" — vừa đọc ngân hàng câu hỏi
  (`exam/question_bank.py`), vừa ghi vào BKT, vừa gọi sang FSRS bridge để
  đồng bộ lịch ngay sau khi có điểm mới.
- `fsrs/bkt_bridge.py` là lớp duy nhất "biết" cả BKT và FSRS — hai module này
  không phụ thuộc trực tiếp vào nhau.

## 3. Frontend — Trang & luồng điều hướng

```mermaid
flowchart LR
    Home["HomePage<br/>/"]
    SubjectList["SubjectListPage<br/>/quiz"]
    Quiz["QuizPage<br/>/quiz/:subjectId"]
    Result["ResultPage<br/>/result/:subjectId"]
    StudyPlan["StudyPlanPage<br/>/study-plan"]
    Dashboard["DashboardPage<br/>/dashboard"]
    Lesson["LessonPage<br/>/lesson/:topicId<br/>(Theory → Flashcard → Quiz)"]

    Home --> SubjectList
    SubjectList --> Quiz
    Quiz --> Result
    Result --> StudyPlan
    Dashboard --> StudyPlan
    StudyPlan --> Lesson
    Lesson -->|"nộp quiz xong"| StudyPlan
```

`ChatbotWidget` (góc dưới phải, mọi trang) gọi `POST /content/ask` độc lập với
luồng trên — không phụ thuộc BKT/FSRS.

## 4. Luồng dữ liệu chính — Một vòng học tập đầy đủ

```mermaid
sequenceDiagram
    actor SV as Sinh viên
    participant FE as Frontend
    participant API as ai-service
    participant BKT
    participant FSRS
    participant RAG as Content (RAG)

    SV->>FE: Làm bài đánh giá năng lực (50 câu/môn)
    FE->>API: POST /assessment/submit
    API->>BKT: record_response() cho từng topic
    API->>FSRS: sync_reviewed_skills()<br/>(chỉ topic Yếu/Trung bình)
    API-->>FE: mastery mới theo topic

    SV->>FE: Mở "Lộ trình ôn tập"
    FE->>API: GET /fsrs/study-plan/{student_id}
    API-->>FE: scheduled[] (cần ôn) + optional[] (đã chắc)

    SV->>FE: Bấm vào 1 topic đang yếu
    FE->>API: POST /content/generate {topic_id}
    API->>RAG: create_study_package(student_id, topic_label)
    RAG-->>API: study_notes + 10 flashcard + quiz 10 câu
    API-->>FE: StudyPackage (~30-90s, có cache session)

    SV->>FE: Học lý thuyết → ôn flashcard → làm mini quiz
    FE->>API: POST /bkt/update {skill_id: topic_id, is_correct}
    API->>BKT: cập nhật P(L) theo từng câu
    API->>FSRS: đồng bộ lại lịch ôn
    API-->>FE: mastery mới

    FE->>SV: Quay lại Lộ trình ôn tập — đã phản ánh tiến bộ thật
```

Đây chính là vòng lặp khép kín: **đánh giá → BKT phân loại → FSRS lên lịch →
RAG sinh nội dung đúng nhu cầu → luyện tập → BKT cập nhật lại → lặp**.

## 5. Lưu trữ dữ liệu

```mermaid
flowchart LR
    subgraph Persistent["Lưu trên đĩa"]
        Bank[("data/question_bank/<br/>assessment_bank.json<br/>250 câu, 5 môn")]
        BM25[("data/bm25_index/<br/>BM25 sparse index")]
        Profiles[("data/profiles/*.json<br/>StudentProfile")]
    end

    subgraph Cloud["Cloud"]
        QdrantDB[("Qdrant Cloud<br/>embedding giáo trình")]
    end

    subgraph Memory["In-memory (mất khi restart)"]
        Trackers[("StudentTracker<br/>theo student_id<br/>— bkt/registry.py")]
        Cards[("FSRS Card<br/>theo student_id<br/>— fsrs/registry.py")]
    end
```

> ⚠️ **Hạn chế hiện tại**: mastery (BKT) và lịch ôn (FSRS) chỉ lưu trong RAM
> theo `student_id`, mất khi restart `ai-service`. Cần thay bằng database
> thật (Postgres/Redis...) trước khi lên production — xem mục tương tự trong
> [`bkt-fsrs-pipeline.md`](bkt-fsrs-pipeline.md#8-giới-hạn-đã-biết--việc-chưa-làm).

## 6. Tech stack

| Layer | Công nghệ |
|---|---|
| Frontend | React 19, TypeScript, Vite, Tailwind CSS, react-router-dom, react-markdown |
| Backend | FastAPI, Pydantic v2, Uvicorn |
| LLM | OpenAI (`gpt-4o-mini`) — chat + embeddings |
| Vector DB | Qdrant Cloud (cosine similarity) |
| Sparse retrieval | BM25 (`rank-bm25`) |
| Reranker | Cohere `rerank-multilingual-v3.0` hoặc Jina reranker |
| Spaced repetition | FSRS v4 (tự cài, không dùng thư viện ngoài) |
| Document loader | Docling (PDF/DOCX/HTML → Markdown) |
