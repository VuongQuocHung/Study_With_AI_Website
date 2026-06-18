# AI Service — Hệ thống AI học tập

FastAPI-based AI microservice cho hệ thống học tập sinh viên PTIT.

## Kiến trúc 4 Module AI

```
ai-service/
├── src/
│   ├── api/                    # FastAPI routers
│   │   ├── bkt_router.py       # BKT endpoints
│   │   ├── fsrs_router.py      # FSRS scheduling endpoints
│   │   ├── content_router.py   # Content generation + Q&A endpoints
│   │   └── exam_router.py      # Exam generation endpoints
│   │
│   ├── modules/                # 4 AI modules chính
│   │   ├── bkt/                # Module 1: Bayesian Knowledge Tracing
│   │   │   ├── model.py        # BKT model (Bayesian update)
│   │   │   ├── tracker.py      # Multi-skill student tracker
│   │   │   └── fitting.py      # EM parameter fitting
│   │   │
│   │   ├── fsrs/               # Module 2: Free Spaced Repetition
│   │   │   ├── scheduler.py    # FSRS v4 algorithm core
│   │   │   ├── optimizer.py    # Parameter optimization
│   │   │   └── models.py       # Card, ReviewLog data models
│   │   │
│   │   ├── content/            # Module 3: Content Generation + Q&A
│   │   │   ├── generator.py    # Lesson content generation
│   │   │   ├── qa_engine.py    # Student Q&A with RAG
│   │   │   ├── summarizer.py   # Curriculum summarization
│   │   │   └── prompts.py      # System prompts & templates
│   │   │
│   │   └── exam/               # Module 4: Exam Generation
│   │       ├── generator.py    # Question generation from curriculum
│   │       ├── difficulty.py   # Difficulty calibration
│   │       └── validator.py    # Generated question validation
│   │
│   ├── core/                   # Shared utilities
│   │   ├── config.py           # App configuration
│   │   ├── database.py         # Database connection
│   │   ├── llm_client.py       # LLM API client (Anthropic)
│   │   └── schemas.py          # Shared Pydantic schemas
│   │
│   └── main.py                 # FastAPI app entry point
│
├── data/
│   ├── curricula/              # Giáo trình các môn (PDF/markdown)
│   ├── question_bank/          # Ngân hàng câu hỏi hiện có
│   └── models/                 # Trained model artifacts
│
├── tests/
│   ├── test_bkt.py             # 17 tests
│   ├── test_fsrs.py
│   ├── test_content.py
│   └── test_exam.py
│
├── requirements.txt
├── Dockerfile
├── .env.example
└── README.md
```

## 4 Module AI

### 1. 🧠 BKT (Bayesian Knowledge Tracing) — Theo dõi kiến thức
- **Mục đích**: Theo dõi xác suất thành thạo P(L) cho từng kỹ năng theo thời gian
- **4 tham số**: P(L₀) init, P(T) learn rate, P(G) guess, P(S) slip
- **Cập nhật**: Bayesian posterior update sau mỗi câu trả lời
- **Input**: Lịch sử trả lời câu hỏi (đúng/sai) per skill
- **Output**: P(mastery) per skill, mastery level, weak skills, priority review list

### 2. 📅 FSRS (Free Spaced Repetition Scheduler) — Lập lịch ôn tập
- **Mục đích**: Tối ưu thời điểm ôn tập để tối đa hóa retention
- **Algorithm**: FSRS v4 (state-of-the-art spaced repetition)
- **Input**: Review history (rating, interval, review date)
- **Output**: Next review date, stability, difficulty, retrievability

### 3. 📖 Content Generation + Q&A — Sinh nội dung & Trợ lý
- **Mục đích**: Sinh nội dung ôn tập từ giáo trình + trả lời thắc mắc
- **Approach**: RAG (Retrieval-Augmented Generation) with LLM
- **Input**: Curriculum documents, student question
- **Output**: Lesson summaries, explanations, Q&A responses

### 4. 📝 Exam Generation — Sinh đề thi
- **Mục đích**: Tự động sinh câu hỏi trắc nghiệm khi ngân hàng đề thiếu
- **Approach**: LLM + difficulty calibration
- **Input**: Topic, difficulty level, question type
- **Output**: Questions with options, correct answer, explanation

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
