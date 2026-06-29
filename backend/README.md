# AI20K Backend — LangGraph Agent Service

Thư mục này tài liệu hóa phần **Backend** chính nằm tại thư mục gốc của dự án. Đây là một dịch vụ API độc lập được xây dựng dựa trên **FastAPI** và kiến trúc tác tử thông minh **LangGraph**, cung cấp khả năng xử lý hội thoại nâng cao theo dạng đồ thị trạng thái (State Graph).

---

## Kiến trúc & Công nghệ sử dụng

*   **Framework chính**: [FastAPI](https://fastapi.tiangolo.com/) phục vụ việc xây dựng API hiệu năng cao với khả năng tự động sinh tài liệu OpenAPI (Swagger).
*   **Workflow Agent**: [LangGraph](https://langchain-ai.github.io/langgraph/) và [LangChain](https://www.langchain.com/) để xây dựng tác tử AI có trạng thái (Stateful Multi-Agent).
*   **LLM Provider**: Sử dụng **OpenAI (`gpt-4o-mini`)** qua thư viện `langchain-openai`.
*   **Cấu hình**: `pydantic-settings` giúp quản lý cấu hình tập trung từ file `.env`.
*   **Lưu trữ (Dự kiến)**: Cấu hình sẵn đường dẫn SQLite (`app.db`) và Chroma Vector DB cho khả năng mở rộng bộ nhớ dài hạn của Agent.

---

## Cấu trúc thư mục mã nguồn

Mã nguồn của Backend được đặt trong thư mục `src/` ở root project:

```text
src/
├── agents/                       # Thành phần cốt lõi của LangGraph Agent
│   ├── nodes/                    # Các bước xử lý trong đồ thị (Nodes)
│   │   └── example_node.py       # Node phân tích (analyze) và phản hồi (respond)
│   ├── tools/                    # Các công cụ bổ trợ Agent có thể gọi (Tools)
│   │   └── example_tool.py       # Công cụ tìm kiếm tri thức & tính toán an toàn
│   ├── graph.py                  # Định nghĩa và biên dịch đồ thị LangGraph (StateGraph)
│   └── state.py                  # Định nghĩa schema trạng thái chung (AgentState)
│
├── api/                          # Định tuyến API
│   └── routes.py                 # Endpoint `/chat` và `/status`
│
├── models/                       # Schema dữ liệu Pydantic
│   └── schemas.py                # Định nghĩa request ChatRequest và response ChatResponse
│
├── services/                     # Khởi tạo các dịch vụ dùng chung
│   └── llm.py                    # Khởi tạo kết nối tới ChatOpenAI
│
├── config.py                     # Quản lý cấu hình & biến môi trường (.env)
└── main.py                       # Điểm khởi chạy FastAPI app (Middleware, lifespan)
```

---

## 🔄 Luồng hoạt động của Agent (LangGraph Workflow)

Khi có yêu cầu gửi tới endpoint `/api/v1/chat`, luồng xử lý sẽ đi qua đồ thị trạng thái được định nghĩa trong `src/agents/graph.py` như sau:

```mermaid
graph TD
    Start([Bắt đầu: Gửi tin nhắn]) --> AnalyzeNode[Node: analyze<br/>Phân tích ý định & câu hỏi]
    AnalyzeNode --> Cond{should_continue?<br/>Kiểm tra lỗi?}
    Cond -- Có lỗi --> EndNode([Kết thúc: Trả về lỗi])
    Cond -- Bình thường --> RespondNode[Node: respond<br/>Tạo câu trả lời từ phân tích]
    RespondNode --> EndNode
```

1.  **Trạng thái chung (`AgentState`)**: Được định nghĩa tại `src/agents/state.py` chứa các thông tin:
    *   `query` (string): Câu hỏi gốc của người dùng.
    *   `analysis` (string): Kết quả phân tích nội bộ.
    *   `response` (string): Câu trả lời cuối cùng để gửi lại cho người dùng.
    *   `error` (string): Lỗi phát sinh nếu có.
2.  **Đồ thị thực thi**:
    *   **analyze**: Nhận `query` từ trạng thái, thực hiện tiền xử lý hoặc phân tích ý định (`analyze_node` trong `example_node.py`).
    *   **should_continue**: Liên kết điều kiện (Conditional Edge). Nếu trạng thái tồn tại khóa `error`, đồ thị rẽ nhánh đi thẳng tới kết thúc `END`. Ngược lại, tiếp tục chuyển sang node `respond`.
    *   **respond**: Gọi mô hình ngôn ngữ lớn để sinh câu trả lời dựa trên kết quả phân tích trước đó (`respond_node` trong `example_node.py`), sau đó kết thúc luồng.

---

## 🛠️ Hướng dẫn cài đặt & Chạy ứng dụng

### 1. Kích hoạt môi trường ảo
*   **Windows (PowerShell)**:
    ```powershell
    .venv\Scripts\Activate.ps1
    ```
*   **macOS / Linux**:
    ```bash
    source .venv/bin/activate
    ```

### 2. Cài đặt thư viện phụ thuộc
Đứng ở thư mục gốc của dự án và chạy:
```bash
pip install -r requirements.txt
```

### 3. Cấu hình biến môi trường `.env`
Tạo file `.env` ở thư mục gốc (hoặc copy từ `.env.example`) và cung cấp khóa API OpenAI:
```env
OPENAI_API_KEY=sk-proj-yourOpenAiKeyHere...
MODEL_NAME=gpt-4o-mini
APP_ENV=development
APP_PORT=8000
```

### 4. Khởi chạy Server Backend
Chạy lệnh uvicorn để khởi chạy server:
```bash
uvicorn src.main:app --reload --host 0.0.0.0 --port 8000
```
*   Tài liệu Swagger UI sẽ hiển thị tại: [http://localhost:8000/docs](http://localhost:8000/docs)
*   Tài liệu ReDoc: [http://localhost:8000/redoc](http://localhost:8000/redoc)

---

## 🔌 Đặc tả các API Endpoints

### 1. Health Check
*   **Đường dẫn**: `GET /health`
*   **Mô tả**: Kiểm tra trạng thái hoạt động của server.
*   **Response mẫu**:
    ```json
    {
      "status": "ok",
      "env": "development"
    }
    ```

### 2. Chat với Agent
*   **Đường dẫn**: `POST /api/v1/chat`
*   **Mô tả**: Gửi tin nhắn để tác tử LangGraph xử lý và phản hồi.
*   **Request Body**:
    ```json
    {
      "message": "2 + 2 bằng mấy?"
    }
    ```
*   **Response mẫu**:
    ```json
    {
      "response": "Kết quả dựa trên phân tích: Phân tích: 2 + 2 bằng mấy?",
      "analysis": "Phân tích: 2 + 2 bằng mấy?"
    }
    ```

### 3. Trạng thái Agent
*   **Đường dẫn**: `GET /api/v1/status`
*   **Mô tả**: Lấy thông tin trạng thái và phiên bản của tác tử.
*   **Response mẫu**:
    ```json
    {
      "status": "ready",
      "agent": "LangGraph Agent v1.0"
    }
    ```

---

## 🌐 Thiết lập Node.js cho Frontend

Mặc dù Backend được phát triển bằng Python, giao diện người dùng (**Frontend**) của hệ thống sử dụng React + Vite và yêu cầu môi trường **Node.js** (khuyến nghị phiên bản LTS v20 hoặc mới hơn).

### 1. Hướng dẫn tải và cài đặt Node.js
*   **Cách 1: Tải trực tiếp (Khuyến nghị)**: Truy cập trang chủ [Node.js Official Website](https://nodejs.org/) để tải và cài đặt phiên bản LTS.
*   **Cách 2: Cài đặt qua Command Line (Windows)**:
    Nếu máy của bạn đã cài đặt trình quản lý gói `winget`, mở PowerShell dưới quyền Admin và chạy:
    ```powershell
    winget install OpenJS.NodeJS.LTS
    ```

### 2. Kiểm tra phiên bản Node.js đã cài đặt
Chạy các lệnh sau trong Terminal để xác minh cài đặt:
```bash
node -v
npm -v
```
> 💡 *Thông tin: Máy của bạn hiện đã được cài đặt sẵn Node.js phiên bản **v20.20.0**.*

### 3. Khởi chạy Frontend
Để cài đặt các gói thư viện và chạy ứng dụng Frontend, thực hiện các lệnh sau:
```bash
cd frontend
npm install
npm run dev
```
