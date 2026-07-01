# Architecture Diagram — VPStudy

Sơ đồ kiến trúc hệ thống **VPStudy** (Vin Practice Study). Các diagram dùng
[Mermaid](https://mermaid.js.org/) — GitHub render trực tiếp. Mô tả prose chi tiết
xem [`architecture.md`](architecture.md); logic BKT↔FSRS xem
[`bkt-fsrs-pipeline.md`](bkt-fsrs-pipeline.md); đặc tả API xem
[`api/api.md`](api/api.md).

Hệ thống gồm **3 service** chạy trong `docker-compose.yml` + MongoDB Atlas +
các dịch vụ AI bên ngoài.

---

## 1. System Context — Toàn cảnh triển khai

```mermaid
flowchart TB
    SV(["👤 Sinh viên"])

    subgraph Browser["Trình duyệt"]
        FE["<b>frontend</b><br/>React 19 + TS + Vite<br/>nginx :5173"]
    end

    subgraph DockerNet["Docker network: c2-network"]
        BE["<b>backend</b><br/>Node.js + Express 5<br/>:8000"]
        AI["<b>ai-service</b><br/>FastAPI (Python 3.12)<br/>:8001 → 8000"]
    end

    subgraph Data["Dữ liệu"]
        Mongo[("MongoDB Atlas<br/>users, courses, topics,<br/>exams, questions,<br/>exam_attempts,<br/>user_topic_states")]
    end

    subgraph External["Dịch vụ AI ngoài"]
        OpenAI["OpenAI<br/>LLM gpt-4o-mini + embeddings"]
        Qdrant["Qdrant Cloud<br/>Vector DB"]
        Rerank["Cohere / Jina<br/>Reranker"]
    end

    SV --> FE
    FE -->|"REST: auth, courses, exams"| BE
    FE -->|"REST: fsrs, content (RAG)"| AI
    BE -->|"Mongoose"| Mongo
    BE -.->|"fire-and-forget<br/>BKT + FSRS"| AI
    AI -->|"PyMongo"| Mongo
    AI --> OpenAI
    AI --> Qdrant
    AI --> Rerank
```

**Điểm mấu chốt:** frontend gọi **hai** service. `backend` phụ trách auth + đề thi
và **ghi** `exam_attempts`; `ai-service` phụ trách AI và **đọc/ghi** `user_topic_states`.
MongoDB Atlas là *source of truth* dùng chung; hai service không gọi lẫn nhau ngoài
một cầu nối *fire-and-forget* sau khi chấm bài.

---

## 2. Container & Component — Bên trong mỗi service

```mermaid
flowchart TB
    subgraph FE["frontend (React)"]
        Pages["pages/<br/>Login, Home, Quiz, Result,<br/>StudyPlan, Dashboard, Lesson"]
        ApiLayer["api/<br/>assessment.ts · content.ts"]
        Auth["context/AuthContext"]
        Pages --> ApiLayer
        Pages --> Auth
    end

    subgraph BE["backend (Express)"]
        Routers["routers/<br/>user.route · course.route"]
        Ctrls["controllers/<br/>user · course"]
        Models["models/ (Mongoose)"]
        Routers --> Ctrls --> Models
    end

    subgraph AI["ai-service (FastAPI)"]
        AR["api/ routers<br/>bkt · fsrs · content"]
        subgraph BKT["modules/bkt"]
            BModel["model.py<br/>update_p_know, mastery_level_for"]
            BTrack["tracker.py<br/>BKTAttemptProcessor"]
            BRepo["repository.py"]
        end
        subgraph FSRS["modules/fsrs"]
            FSched["scheduler.py"]
            FSvc["service.py"]
            FRepo["repository.py"]
        end
        subgraph CNT["modules/content (RAG)"]
            RAG["rag_engine.py"]
            Ret["retrieval/"]
            Gen["generation/"]
            Out["output/"]
        end
        AR --> BTrack --> BModel
        BTrack --> BRepo
        AR --> FSvc --> FSched
        FSvc --> FRepo
        AR --> RAG --> Ret
        RAG --> Gen
        RAG --> Out
    end

    ApiLayer -->|HTTP| Routers
    ApiLayer -->|HTTP| AR
    Ctrls -.->|fire-and-forget| AR
    Models --> DB[("MongoDB")]
    BRepo --> DB
    FRepo --> DB
```

---

## 3. Sequence — Vòng học tập khép kín

```mermaid
sequenceDiagram
    actor SV as Sinh viên
    participant FE as frontend
    participant BE as backend (:8000)
    participant AI as ai-service (:8001)
    participant DB as MongoDB Atlas

    Note over SV,DB: Đăng nhập
    SV->>FE: email + mật khẩu
    FE->>BE: POST /api/v1/users/login
    BE->>DB: kiểm tra user (bcrypt)
    BE-->>FE: set cookie JWT

    Note over SV,DB: Làm bài & chấm điểm
    SV->>FE: Chọn đề, làm bài
    FE->>BE: GET /courses/exams/:id/questions
    BE-->>FE: câu hỏi (ẩn đáp án)
    SV->>FE: Nộp bài
    FE->>BE: POST /courses/exams/:id/submit
    BE->>DB: chấm điểm + lưu exam_attempts
    BE-->>FE: kết quả (trả ngay)

    Note over BE,AI: Fire-and-forget (không chặn response)
    BE->>AI: POST /bkt/exam-attempts/{id}/process
    AI->>DB: đọc attempt → cập nhật user_topic_states.bkt
    BE->>AI: POST /fsrs/initialize-from-bkt
    AI->>DB: cập nhật user_topic_states.fsrs

    Note over SV,DB: Lộ trình & học liệu cá nhân hóa
    SV->>FE: Mở "Lộ trình ôn tập"
    FE->>AI: GET /fsrs/study-plan/{student_id}
    AI->>DB: đọc user_topic_states
    AI-->>FE: scheduled[] + optional[]
    SV->>FE: Chọn 1 topic yếu
    FE->>AI: POST /content/generate {topic_id}
    AI->>AI: RAG: retrieve giáo trình + LLM
    AI-->>FE: lý thuyết + flashcard + quiz (~30-90s)
    SV->>FE: Học → làm mini quiz → hỏi chatbot
    FE->>AI: POST /content/ask (streaming)
    AI-->>FE: câu trả lời token-by-token
```

> 🔁 Vòng lặp khép lại khi sinh viên làm bài (đề thi) tiếp theo: `exam_attempts` mới
> → BKT cập nhật `p_know` → FSRS đổi lịch → lộ trình phản ánh tiến bộ thật.

---

## 4. Data Model — MongoDB Atlas

```mermaid
erDiagram
    users ||--o{ exam_attempts : "làm bài"
    users ||--o{ user_topic_states : "có trạng thái"
    courses ||--o{ topics : "gồm"
    courses ||--o{ exams : "có"
    courses ||--o{ questions : "chứa"
    exams ||--o{ exam_attempts : "sinh ra"
    topics ||--o{ user_topic_states : "được theo dõi"

    users {
        string _id "sv_xxxx"
        string email UK
        string password "bcrypt"
        string full_name
        string role
    }
    courses {
        string _id
        string name
        bool is_published
    }
    topics {
        string _id
        string course_id
        string name
        object bkt_default_params
    }
    exams {
        string _id
        string course_id
        array question_ids
        int time_limit_minutes
    }
    questions {
        string _id
        array topic_ids
        string stem
        array options
        array correct_option_ids
    }
    exam_attempts {
        objectid _id
        string user_id
        string exam_id
        string status
        array answers
    }
    user_topic_states {
        string user_id
        string topic_id
        object bkt "p_know, mastery_level"
        object fsrs "stability, due_at"
    }
```

`backend` (Mongoose) chủ yếu ghi `users`/`exam_attempts`; `ai-service` (PyMongo) chủ
yếu ghi `user_topic_states`. `courses/topics/exams/questions` là dữ liệu seed/nội dung.

---

## 5. RAG Pipeline — modules/content

```mermaid
flowchart LR
    subgraph Ingest["Ingestion (offline)"]
        Doc["Giáo trình<br/>PDF/DOCX"] --> Load["docling<br/>→ Markdown"]
        Load --> Chunk["chunker"]
        Chunk --> Meta["metadata_generator"]
        Meta --> Emb1["embed (OpenAI)"]
        Emb1 --> QdrantW[("Qdrant")]
        Chunk --> BM25W[("BM25 index")]
    end

    subgraph Query["Query (runtime)"]
        Q["Câu hỏi / topic"] --> QT["query_transformer"]
        QT --> Hybrid["hybrid_searcher<br/>semantic + BM25"]
        QdrantW -.-> Hybrid
        BM25W -.-> Hybrid
        Hybrid --> RRF["rrf_fusion"]
        RRF --> Rank["reranker<br/>Cohere/Jina"]
        Rank --> Comp["compressor"]
        Comp --> LLM["generation<br/>OpenAI gpt-4o-mini"]
        LLM --> Out2["StudyPackage / câu trả lời"]
    end
```

---

## 6. Deployment — Docker Compose

```mermaid
flowchart TB
    subgraph Host["Host / máy chủ"]
        subgraph Compose["docker-compose (c2-network)"]
            C1["c2-frontend<br/>nginx :5173→80"]
            C2["c2-backend<br/>node :8000"]
            C3["c2-ai-service<br/>uvicorn :8001→8000<br/>volume: ./ai-service/data"]
        end
    end
    Cloud1[("MongoDB Atlas")]
    Cloud2["OpenAI / Qdrant / Cohere"]

    C1 --> C2
    C1 --> C3
    C2 --> C3
    C2 --> Cloud1
    C3 --> Cloud1
    C3 --> Cloud2
```

- `frontend` build tĩnh, serve bằng nginx; URL backend/ai-service nhúng lúc build qua
  `args` (`VITE_API_BASE_URL`, `VITE_BACKEND_URL`).
- `frontend` depends_on `backend` (started) + `ai-service` (healthy); `backend`
  depends_on `ai-service` (healthy).
- Mỗi service có `.env` riêng: `backend/.env`, `ai-service/.env`.
