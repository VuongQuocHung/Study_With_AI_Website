# API Documentation — AI Learning Platform

Tài liệu này cung cấp mô tả chi tiết về các API Endpoint của hệ thống **AI Learning Platform** phục vụ sinh viên PTIT.

Hệ thống bao gồm hai FastAPI server độc lập và một Express backend:
1. **LangGraph Agent (Root Backend)**: Chạy trên cổng mặc định `8000` (ở thư mục gốc), cung cấp Chatbot Agent nâng cao xử lý qua LangGraph workflow.
2. **Node.js Express Backend (backend)**: Chạy trên cổng mặc định `8000` (ở thư mục `backend/`), cung cấp các tính năng xác thực người dùng (login, logout, register) kết nối với MongoDB Atlas.
3. **AI Learning Service (ai-service)**: Chạy trên cổng mặc định `8000` (hoặc cổng cấu hình khác như `:8000/api/v1/...`), cung cấp các tính năng lõi về BKT, FSRS, RAG Content Generation, Exam Generation và Assessment.

---

## 📌 Quy ước chung (General Conventions)

*   **Định dạng dữ liệu**: `application/json` cho cả Request và Response.
*   **Định danh Sinh viên (`student_id`)**: Hệ thống sử dụng cơ chế in-memory registry dựa trên `student_id` (ví dụ: `sv_xxxxxx`). ID này được lưu ở LocalStorage phía frontend để định danh sinh viên.
*   **Lưu trữ dữ liệu (In-Memory)**: Hiện tại, trạng thái học tập của sinh viên (BKT tracker) và lịch ôn tập (FSRS cards) được lưu trữ **in-memory** trong RAM. Khi restart server dữ liệu sẽ bị reset (cần kết nối Database thực tế như PostgreSQL/Redis trước khi deploy production).

---

## 1. API LangGraph Agent (Root Backend)

Server API này được định nghĩa tại `src/main.py` ở thư mục gốc của project. Cung cấp API chatbot sử dụng workflow của LangGraph.

### 1.1. Kiểm tra trạng thái Server (Health Check)
*   **Endpoint**: `GET /health`
*   **Mô tả**: Kiểm tra xem server agent có đang hoạt động hay không.
*   **Request**: Không có
*   **Response**: `200 OK`
    ```json
    {
      "status": "ok",
      "env": "development"
    }
    ```

### 1.2. Chat với AI Agent (LangGraph Workflow)
*   **Endpoint**: `POST /api/v1/chat`
*   **Mô tả**: Gửi tin nhắn từ người dùng, chạy qua LangGraph workflow để phân tích ý định (`analyze_node`) và phản hồi (`respond_node`).
*   **Request Body**: `ChatRequest`
    *   `message` (string, required): Nội dung tin nhắn của user (từ 1 đến 5000 ký tự).
    ```json
    {
      "message": "Giải thích cho mình về cây nhị phân tìm kiếm."
    }
    ```
*   **Response**: `ChatResponse` (200 OK)
    *   `response` (string): Phản hồi từ agent.
    *   `analysis` (string): Kết quả phân tích nội bộ từ các node của LangGraph.
    ```json
    {
      "response": "Kết quả dựa trên phân tích: Phân tích: Giải thích cho mình về cây nhị phân tìm kiếm.",
      "analysis": "Phân tích: Giải thích cho mình về cây nhị phân tìm kiếm."
    }
    ```

### 1.3. Trạng thái hoạt động của Agent
*   **Endpoint**: `GET /api/v1/status`
*   **Mô tả**: Trả về thông tin phiên bản và trạng thái sẵn sàng của AI Agent.
*   **Request**: Không có
*   **Response**: `200 OK`
    ```json
    {
      "status": "ready",
      "agent": "LangGraph Agent v1.0"
    }
    ```

---

## 2. API Node.js Express Backend (backend)

Dịch vụ backend được xây dựng trên **Node.js + Express** và kết nối tới **MongoDB** (chạy tại cổng mặc định `8000` của thư mục `backend/`). Cung cấp các tính năng quản lý tài khoản người dùng và xác thực.

### 2.1. Đăng ký tài khoản (Register / Sign Up)
*   **Endpoint**: `POST /users/register` (hoặc `POST /api/v1/users/register`)
*   **Mô tả**: Tạo tài khoản người dùng mới (học sinh, giáo viên hoặc admin) và lưu thông tin mã hóa mật khẩu vào MongoDB.
*   **Request Body**:
    *   `email` (string, required): Địa chỉ email (phải là duy nhất).
    *   `password` (string, required): Mật khẩu người dùng.
    *   `full_name` (string, required): Tên đầy đủ của người dùng.
    *   `role` (string, optional): Quyền hạn (`student` | `teacher` | `admin`, mặc định: `student`).
    *   `timezone` (string, optional): Múi giờ của người dùng (mặc định: `Asia/Ho_Chi_Minh`).
    ```json
    {
      "email": "student1@ptit.edu.vn",
      "password": "123456password",
      "full_name": "Nguyễn Văn Sinh Viên"
    }
    ```
*   **Response**: (201 Created)
    ```json
    {
      "code": 201,
      "message": "Đăng ký tài khoản thành công!",
      "data": {
        "_id": "667eba1234abcd567890efab",
        "email": "student1@ptit.edu.vn",
        "full_name": "Nguyễn Văn Sinh Viên",
        "role": "student",
        "is_active": true,
        "timezone": "Asia/Ho_Chi_Minh",
        "created_at": "2026-06-27T17:18:15.000Z",
        "updated_at": "2026-06-27T17:18:15.000Z"
      }
    }
    ```

### 2.2. Đăng nhập tài khoản (Login / Sign In)
*   **Endpoint**: `POST /users/login` (hoặc `POST /api/v1/users/login`)
*   **Mô tả**: Xác thực thông tin đăng nhập, trả về mã Token JWT sử dụng cho các yêu cầu bảo mật tiếp theo.
*   **Request Body**:
    *   `email` (string, required): Địa chỉ email đăng nhập.
    *   `password` (string, required): Mật khẩu của tài khoản.
    ```json
    {
      "email": "student1@ptit.edu.vn",
      "password": "123456password"
    }
    ```
*   **Response**: (200 OK)
    ```json
    {
      "code": 200,
      "message": "Đăng nhập thành công!",
      "token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpZCI6...",
      "data": {
        "_id": "667eba1234abcd567890efab",
        "email": "student1@ptit.edu.vn",
        "full_name": "Nguyễn Văn Sinh Viên",
        "role": "student",
        "is_active": true,
        "timezone": "Asia/Ho_Chi_Minh",
        "created_at": "2026-06-27T17:18:15.000Z",
        "updated_at": "2026-06-27T17:18:20.123Z",
        "last_login_at": "2026-06-27T17:18:20.123Z"
      }
    }
    ```

### 2.3. Đăng xuất tài khoản (Logout / Sign Out)
*   **Endpoint**: `POST /users/logout` (hoặc `POST /api/v1/users/logout`)
*   **Mô tả**: Hủy phiên làm việc đăng nhập của người dùng.
*   **Request**: Không có
*   **Response**: (200 OK)
    ```json
    {
      "code": 200,
      "message": "Đăng xuất thành công!"
    }
    ```

### 2.4. Lấy danh sách khóa học, chủ đề và kỳ thi (Get Courses)
*   **Endpoint**: `GET /courses`
*   **Mô tả**: Lấy danh sách toàn bộ các môn học (khóa học), bao gồm cả danh sách các chủ đề (topics) và thông tin về các kỳ thi (exams) đi kèm của môn học đó.
*   **Request**: Không có
*   **Response**: (200 OK)
    ```json
    [
      {
        "_id": "network",
        "name": "Mạng máy tính",
        "owner_id": "admin1",
        "is_published": true,
        "createdAt": "2026-06-27T10:30:00.000Z",
        "id": "network",
        "icon": "🌐",
        "color": "info",
        "difficulty": "Trung bình",
        "description": "Mô tả chi tiết cho môn học này",
        "topics": [
          "Mô hình OSI",
          "Giao thức TCP/IP",
          "Hệ thống tên miền DNS",
          "Giao thức HTTP",
          "Chia mạng con",
          "Định tuyến",
          "Bảo mật mạng",
          "Lập trình socket"
        ],
        "exams": [
          {
            "name": "Thi cuối kỳ - Mạng máy tính",
            "questionCount": 50,
            "duration": 90
          },
          {
            "name": "Luyện tập tổng hợp - Mạng máy tính",
            "questionCount": 50,
            "duration": 60
          }
        ],
        "questionCount": 100,
        "duration": 150
      }
    ]
    ```

### 2.5. Lấy danh sách câu hỏi của một kỳ thi (Get Exam Questions)
*   **Endpoint**: `GET /courses/exams/:examId/questions`
*   **Mô tả**: Truy vấn cơ sở dữ liệu MongoDB để lấy danh sách toàn bộ các câu hỏi thuộc về kỳ thi được chỉ định bởi `examId`, đồng thời định dạng lại thuộc tính `options` và `difficulty` để tương thích với cấu trúc của Frontend.
*   **Path Parameters**:
    *   `examId` (string, required): ID của kỳ thi cần lấy câu hỏi (ví dụ: `exam_dsa_final_2026`).
*   **Response**: (200 OK)
    *   `subject` (string): Tên kỳ thi.
    *   `duration` (integer): Thời gian thi giới hạn (phút).
    *   `questions` (List[AssessmentQuestion]): Danh sách câu hỏi.
        *   `id` (string): ID câu hỏi.
        *   `question` (string): Nội dung câu hỏi.
        *   `options` (dict): Các phương án chọn dưới dạng `{ "A": "...", "B": "...", ... }`.
        *   `difficulty` (string): Độ khó (`easy` | `medium` | `hard`).
        *   `topics` (List[string]): Các chủ đề mà câu hỏi này đánh giá.
    ```json
    {
      "subject": "Thi cuối kỳ - Cấu trúc dữ liệu & giải thuật",
      "duration": 90,
      "questions": [
        {
          "id": "q_ctdl_gt_001",
          "question": "Truy cập phần tử tại chỉ số i của mảng (array) có độ phức tạp thời gian là gì?",
          "options": {
            "A": "O(1)",
            "B": "O(n)",
            "C": "O(log n)",
            "D": "O(n^2)"
          },
          "difficulty": "easy",
          "topics": ["array1d"]
        }
      ]
    }
    ```

### 2.6. Nộp bài thi và chấm điểm kì thi (Submit Exam)
*   **Endpoint**: `POST /courses/exams/:examId/submit`
*   **Mô tả**: Nhận danh sách câu trả lời của sinh viên cho đề thi, thực hiện chấm điểm ở phía server dựa trên dữ liệu thật từ MongoDB, lưu bản ghi lượt thi (`ExamAttempt` collection) và tính toán tỷ lệ làm đúng trên từng topic (`updated_skills`) để hiển thị biểu đồ trên Frontend.
*   **Path Parameters**:
    *   `examId` (string, required): ID của kỳ thi (ví dụ: `exam_dsa_mock_2026`).
*   **Request Body**:
    *   `student_id` (string, required): ID của sinh viên nộp bài.
    *   `answers` (List[Answer]): Danh sách câu trả lời.
        *   `question_id` (string, required): ID câu hỏi.
        *   `selected` (string, required): Phương án đã chọn (`A` | `B` | `C` | `D`).
    ```json
    {
      "student_id": "sv_9f2a4b8c",
      "answers": [
        {
          "question_id": "q_ctdl_gt_001",
          "selected": "A"
        }
      ]
    }
    ```
*   **Response**: (200 OK)
    *   `student_id` (string): ID sinh viên.
    *   `subject` (string): Tên kì thi.
    *   `score` (float): Điểm số (từ 0.0 đến 1.0).
    *   `results` (List[GradedItem]): Chi tiết kết quả chấm điểm từng câu.
        *   `question_id` (string): ID câu hỏi.
        *   `topics` (List[string]): Các chủ đề của câu hỏi.
        *   `is_correct` (boolean): Kết quả đúng/sai.
        *   `correct_answer` (string): Đáp án đúng thực tế.
        *   `explanation` (string): Giải thích đáp án.
    *   `updated_skills` (List[SkillMastery]): Thống kê chi tiết năng lực đạt được trên từng topic sau bài thi.
    *   `weak_skills` (List[string]): Danh sách topic yếu cần cải thiện (`accuracy < 0.4`).
    ```json
    {
      "student_id": "sv_9f2a4b8c",
      "subject": "Thi cuối kỳ - Cấu trúc dữ liệu & giải thuật",
      "score": 1.0,
      "results": [
        {
          "question_id": "q_ctdl_gt_001",
          "topics": ["array1d"],
          "is_correct": true,
          "correct_answer": "A",
          "explanation": "Mảng lưu trữ liên tục trong bộ nhớ nên có thể tính địa chỉ phần tử trực tiếp từ chỉ số, truy cập O(1)."
        }
      ],
      "updated_skills": [
        {
          "skill_id": "array1d",
          "p_mastery": 1.0,
          "level": "Thành thạo",
          "is_mastered": true,
          "attempts": 1,
          "accuracy": 1.0,
          "predict_correct": 1.0
        }
      ],
      "weak_skills": []
    }
    ```

### 2.7. Lấy lịch sử làm bài thi (Get Exam History)
*   **Endpoint**: `GET /courses/exams/attempts/history`
*   **Mô tả**: Lấy danh sách toàn bộ các lượt làm bài thi (attempts) của học sinh từ database, tự động map thông tin tên môn học và tên kỳ thi tương ứng.
*   **Query Parameters**:
    *   `student_id` (string, required): ID của sinh viên (ví dụ: `sv_9f2a4b8c`).
*   **Response**: (200 OK)
    *   Trả về danh sách các lượt làm bài thi:
        *   `id` (string): ID lượt làm bài.
        *   `examId` (string): ID bài thi.
        *   `examName` (string): Tên bài thi.
        *   `courseName` (string): Tên môn học.
        *   `attemptNumber` (integer): Số thứ tự lượt làm bài.
        *   `status` (string): Trạng thái (`submitted`, v.v.).
        *   `score` (float): Điểm số tỉ lệ (từ 0.0 đến 1.0).
        *   `totalQuestions` (integer): Tổng số câu hỏi của đề thi.
        *   `correctCount` (integer): Số câu làm đúng.
        *   `accuracy` (float): Tỉ lệ chính xác.
        *   `submittedAt` (string): Ngày giờ nộp bài (ISO Datetime).
        *   `durationMs` (integer): Thời gian làm bài thực tế (mili giây).
    ```json
    [
      {
        "id": "667eba6878abcd1234567890",
        "examId": "exam_oop_mock_2026",
        "examName": "Luyện tập tổng hợp - Lập trình hướng đối tượng",
        "courseName": "Lập trình hướng đối tượng (OOP)",
        "attemptNumber": 1,
        "status": "submitted",
        "score": 0.9,
        "totalQuestions": 50,
        "correctCount": 45,
        "accuracy": 0.9,
        "submittedAt": "2026-06-28T07:00:34.976Z",
        "durationMs": 120000
      }
    ]
    ```

---

## 3. API AI Learning Service (ai-service)

Server chính phục vụ học tập thông minh cho sinh viên. Được định nghĩa tại `ai-service/src/main.py`.

### 3.1. Kiểm tra trạng thái AI Service (Health Check)
*   **Endpoint**: `GET /health`
*   **Mô tả**: Kiểm tra trạng thái hoạt động của AI Service.
*   **Response**: `200 OK`
    ```json
    {
      "status": "ok",
      "service": "ai-service"
    }
    ```

---

### 3.2. Nhóm API Assessment — Đánh giá năng lực đầu vào

Hỗ trợ sinh viên thực hiện bài kiểm tra 50 câu trắc nghiệm cho mỗi môn học để thiết lập bản đồ kiến thức ban đầu (BKT).

#### 3.2.1. Lấy danh sách môn học hỗ trợ đánh giá
*   **Endpoint**: `GET /api/v1/assessment/subjects`
*   **Mô tả**: Trả về danh sách các môn học hiện có dữ liệu đề kiểm tra đánh giá năng lực đầu vào.
*   **Response**: `List[AssessmentSubjectInfo]`
    *   `subject` (string): Mã môn học (ví dụ: `dsa`, `dbms`, `os`, `cn`, `oop`).
    *   `name` (string): Tên hiển thị của môn học.
    *   `total_questions` (integer): Tổng số câu hỏi có sẵn trong ngân hàng đề.
    ```json
    [
      {
        "subject": "dbms",
        "name": "Cơ sở dữ liệu",
        "total_questions": 50
      },
      {
        "subject": "dsa",
        "name": "Cấu trúc dữ liệu & Giải thuật",
        "total_questions": 50
      }
    ]
    ```

#### 3.2.2. Lấy đề thi đánh giá năng lực đầu vào
*   **Endpoint**: `GET /api/v1/assessment/{subject}`
*   **Mô tả**: Lấy danh sách câu hỏi của một môn học cụ thể. Output ẩn đáp án đúng và giải thích để tránh gian lận.
*   **Path Parameters**:
    *   `subject` (string): Mã môn học (ví dụ: `dbms`, `dsa`, ...).
*   **Query Parameters**:
    *   `limit` (integer, optional): Số lượng câu hỏi muốn lấy (từ 1 đến 50).
*   **Response**: `AssessmentResponse`
    *   `subject` (string): Mã môn học.
    *   `questions` (List[AssessmentQuestionOut]): Danh sách câu hỏi.
        *   `id` (string): ID câu hỏi.
        *   `subject` (string): Môn học.
        *   `topics` (List[string]): Các chủ đề/kỹ năng mà câu hỏi này đánh giá.
        *   `question` (string): Nội dung câu hỏi.
        *   `options` (dict): Danh sách lựa chọn, dạng `{ "A": "...", "B": "...", ... }`.
        *   `difficulty` (string): Độ khó (`easy`, `medium`, `hard`).
    ```json
    {
      "subject": "dbms",
      "questions": [
        {
          "id": "dbms_q1",
          "subject": "dbms",
          "topics": ["sql_basic"],
          "question": "Câu lệnh SQL nào dùng để truy vấn dữ liệu?",
          "options": {
            "A": "SELECT",
            "B": "INSERT",
            "C": "UPDATE",
            "D": "DELETE"
          },
          "difficulty": "easy"
        }
      ]
    }
    ```

#### 3.2.3. Nộp bài đánh giá năng lực đầu vào
*   **Endpoint**: `POST /api/v1/assessment/submit`
*   **Mô tả**: Chấm bài thi của sinh viên, tính điểm số, thực hiện Bayesian update cho từng topic thông qua BKT, đồng thời đồng bộ lịch ôn tập FSRS cho các topic có kết quả Yếu hoặc Trung bình.
*   **Request Body**: `AssessmentSubmitRequest`
    *   `student_id` (string, required): Mã số sinh viên.
    *   `subject` (string, required): Mã môn học.
    *   `answers` (List[AssessmentAnswer]): Danh sách câu trả lời của sinh viên.
        *   `question_id` (string): ID câu hỏi.
        *   `selected` (string): Đáp án đã chọn (`A`, `B`, `C` hoặc `D`).
    ```json
    {
      "student_id": "sv_9f2a4b8c",
      "subject": "dbms",
      "answers": [
        {
          "question_id": "dbms_q1",
          "selected": "A"
        }
      ]
    }
    ```
*   **Response**: `AssessmentSubmitResponse`
    *   `student_id` (string): Mã số sinh viên.
    *   `subject` (string): Mã môn học.
    *   `score` (float): Tỉ lệ câu trả lời đúng (từ 0.0 đến 1.0).
    *   `results` (List[AssessmentResultItem]): Chi tiết chấm điểm từng câu hỏi.
        *   `question_id` (string): ID câu hỏi.
        *   `topics` (List[string]): Các chủ đề liên quan.
        *   `is_correct` (boolean): Kết quả đúng/sai.
        *   `correct_answer` (string): Đáp án đúng thực tế.
        *   `explanation` (string): Giải thích chi tiết cho câu hỏi.
    *   `updated_skills` (List[SkillMastery]): Trạng thái thành thạo BKT mới nhất của các topic bị ảnh hưởng (xem định nghĩa ở phần BKT).
    *   `weak_skills` (List[string]): Danh sách các topic bị xếp loại Yếu (`P(L) < 0.4`) sau khi nộp bài.
    ```json
    {
      "student_id": "sv_9f2a4b8c",
      "subject": "dbms",
      "score": 1.0,
      "results": [
        {
          "question_id": "dbms_q1",
          "topics": ["sql_basic"],
          "is_correct": true,
          "correct_answer": "A",
          "explanation": "Câu lệnh SELECT được dùng để truy vấn dữ liệu từ database."
        }
      ],
      "updated_skills": [
        {
          "skill_id": "sql_basic",
          "p_mastery": 0.28,
          "level": "Yếu",
          "is_mastered": false,
          "attempts": 1,
          "accuracy": 1.0,
          "predict_correct": 0.3525
        }
      ],
      "weak_skills": ["sql_basic"]
    }
    ```

---

### 3.3. Nhóm API BKT — Theo dõi mức độ thành thạo kiến thức

Sử dụng mô hình Bayesian Knowledge Tracing (BKT) để cập nhật xác suất thành thạo $P(L)$ của sinh viên trên từng kỹ năng/chủ đề cụ thể.

#### 3.3.1. Cập nhật mức độ thành thạo (BKT Bayesian Update)
*   **Endpoint**: `POST /api/v1/bkt/update`
*   **Mô tả**: Cập nhật xác suất thành thạo của một hoặc nhiều skill sau khi sinh viên hoàn thành các lượt luyện tập (ví dụ mini-quiz). Sau khi cập nhật BKT, tự động đồng bộ lịch ôn tập FSRS cho các topic Yếu/Trung bình.
*   **Request Body**: `BKTUpdateRequest`
    *   `student_id` (string, required): Mã số sinh viên.
    *   `responses` (List[SkillResponse]): Danh sách câu trả lời.
        *   `skill_id` (string): ID của topic/kỹ năng (ví dụ `binary_tree`, `sql_join`).
        *   `is_correct` (boolean): Trả lời đúng (`true`) hoặc sai (`false`).
        *   `question_id` (string, optional): ID câu hỏi.
        *   `response_time_ms` (integer, optional): Thời gian làm bài tính bằng mili giây.
    ```json
    {
      "student_id": "sv_9f2a4b8c",
      "responses": [
        {
          "skill_id": "sql_join",
          "is_correct": true
        }
      ]
    }
    ```
*   **Response**: `BKTUpdateResponse`
    *   `student_id` (string): Mã số sinh viên.
    *   `updated_skills` (List[SkillMastery]): Thông tin chi tiết các skill vừa cập nhật:
        *   `skill_id` (string): ID kỹ năng.
        *   `p_mastery` (float): Xác suất thành thạo $P(L)$ hiện tại (từ 0.0 đến 1.0).
        *   `level` (string): Xếp hạng năng lực (`Yếu` | `Trung bình` | `Tốt` | `Thành thạo`).
        *   `is_mastered` (boolean): Đã thành thạo hay chưa (Mastered nếu $P(L) \ge 0.95$).
        *   `attempts` (integer): Tổng số lần trả lời (số lượt quan sát).
        *   `accuracy` (float): Tỉ lệ làm đúng trung bình trên skill này.
        *   `predict_correct` (float): Dự đoán xác suất làm đúng câu tiếp theo $P(Correct)$.
    *   `weak_skills` (List[string]): Các skill có $P(L) < 0.4$.
    ```json
    {
      "student_id": "sv_9f2a4b8c",
      "updated_skills": [
        {
          "skill_id": "sql_join",
          "p_mastery": 0.28,
          "level": "Yếu",
          "is_mastered": false,
          "attempts": 1,
          "accuracy": 1.0,
          "predict_correct": 0.3525
        }
      ],
      "weak_skills": ["sql_join"]
    }
    ```

#### 3.3.2. Lấy dữ liệu Dashboard tổng quan năng lực
*   **Endpoint**: `GET /api/v1/bkt/dashboard/{student_id}`
*   **Mô tả**: Lấy bản đồ năng lực tổng quát của sinh viên trên tất cả các kỹ năng được theo dõi.
*   **Path Parameters**:
    *   `student_id` (string): ID sinh viên.
*   **Response**: `BKTDashboardResponse`
    *   `student_id` (string): ID sinh viên.
    *   `skills` (List[SkillMastery]): Danh sách toàn bộ skill kèm các tham số thành thạo.
    *   `priority_review` (List[dict]): Danh sách các kỹ năng yếu cần được ưu tiên ôn tập trước.
    *   `overall_mastery` (float): Điểm thành thạo trung bình của sinh viên trên tất cả các chủ đề.
    ```json
    {
      "student_id": "sv_9f2a4b8c",
      "skills": [
        {
          "skill_id": "sql_join",
          "p_mastery": 0.28,
          "level": "Yếu",
          "is_mastered": false,
          "attempts": 1,
          "accuracy": 1.0,
          "predict_correct": 0.3525
        }
      ],
      "priority_review": [
        {
          "skill_id": "sql_join",
          "p_mastery": 0.28,
          "level": "Yếu",
          "attempts": 1,
          "subject": "Cơ sở dữ liệu"
        }
      ],
      "overall_mastery": 0.28
    }
    ```

#### 3.3.3. Dự đoán xác suất trả lời đúng câu tiếp theo
*   **Endpoint**: `GET /api/v1/bkt/predict/{student_id}/{skill_id}`
*   **Mô tả**: Dự đoán khả năng làm đúng của sinh viên ở lượt tiếp theo đối với kỹ năng được chọn dựa trên trạng thái BKT hiện tại.
*   **Path Parameters**:
    *   `student_id` (string): ID sinh viên.
    *   `skill_id` (string): ID kỹ năng.
*   **Response**: `200 OK`
    ```json
    {
      "student_id": "sv_9f2a4b8c",
      "skill_id": "sql_join",
      "p_mastery": 0.28,
      "predict_correct": 0.3525,
      "is_mastered": false
    }
    ```

---

### 3.4. Nhóm API FSRS — Lập lịch ôn tập ngắt quãng (Spaced Repetition)

Sử dụng thuật toán Free Spaced Repetition Scheduler (FSRS v4) để tính toán forgetting curve (độ bền thông tin, độ khó, khả năng phục hồi kiến thức) và lên lịch ôn tập thông minh cho sinh viên.

#### 3.4.1. Đánh giá chất lượng ôn tập Flashcard (Review Card)
*   **Endpoint**: `POST /api/v1/fsrs/review`
*   **Mô tả**: Ghi nhận đánh giá chủ quan của sinh viên sau khi ôn một flashcard và tính toán thời điểm ôn tập tiếp theo.
*   **Request Body**: `ReviewRequest`
    *   `card_id` (string, required): ID của Flashcard cần ôn.
    *   `student_id` (string, required): Mã số sinh viên.
    *   `rating` (integer, required): Mức độ nhớ (`1` - Again / Quên hoàn toàn, `2` - Hard / Nhớ mang máng, `3` - Good / Nhớ tốt, `4` - Easy / Nhớ rất dễ dàng).
    *   `review_date` (string, optional): Thời gian thực hiện review (mặc định là UTC hiện tại).
    ```json
    {
      "card_id": "card_dbms_join_01",
      "student_id": "sv_9f2a4b8c",
      "rating": 3
    }
    ```
*   **Response**: `ScheduleResponse`
    *   `card_id` (string): ID flashcard.
    *   `next_review` (string): Thời điểm đến hạn ôn tiếp theo (ISO Datetime).
    *   `interval_days` (integer): Khoảng thời gian giãn cách tới lần ôn sau (tính theo ngày).
    *   `stability` (float): Độ bền trí nhớ (Stability).
    *   `difficulty` (float): Độ khó của flashcard đối với người học (Difficulty).
    *   `retrievability` (float): Xác suất có thể nhớ lại kiến thức tại thời điểm hiện tại (Retrievability).
    ```json
    {
      "card_id": "card_dbms_join_01",
      "next_review": "2026-06-29T22:45:00.123456",
      "interval_days": 3,
      "stability": 2.95,
      "difficulty": 5.12,
      "retrievability": 0.9
    }
    ```

#### 3.4.2. Lấy danh sách Flashcard đến hạn ôn tập trong ngày
*   **Endpoint**: `GET /api/v1/fsrs/due-cards`
*   **Mô tả**: Trả về danh sách các flashcard có thời gian ôn tập tiếp theo (`next_review`) nhỏ hơn hoặc bằng thời gian hiện tại của sinh viên.
*   **Query Parameters**:
    *   `student_id` (string, required): ID sinh viên.
    *   `limit` (integer, optional): Số lượng card tối đa trả về (mặc định: 20).
*   **Response**: `200 OK`
    ```json
    {
      "student_id": "sv_9f2a4b8c",
      "due_cards": [
        {
          "card_id": "card_dbms_join_01",
          "next_review": "2026-06-27T12:00:00",
          "state": 1
        }
      ],
      "total": 1
    }
    ```

#### 3.4.3. Lấy Lộ trình ôn tập cá nhân hóa (BKT ⇄ FSRS Study Plan)
*   **Endpoint**: `GET /api/v1/fsrs/study-plan/{student_id}`
*   **Mô tả**: Endpoint cực kỳ quan trọng tổng hợp thông tin từ cả BKT và FSRS để sinh ra lộ trình học tập cá nhân hóa:
    *   `scheduled`: Gồm các topic **Yếu / Trung bình** đã được FSRS lập lịch ôn tập cụ thể (bao gồm khoảng giãn cách ngày, độ khó, ngày đến hạn ôn).
    *   `optional`: Gồm các topic **Tốt / Thành thạo**. Không ép buộc thời điểm ôn tập cụ thể. Tuy nhiên, nếu một topic quá lâu không được ôn lại (mặc định > 60 ngày), trường `is_stale` sẽ đổi thành `true` để khuyến khích ôn lại để tránh "quên ngầm".
*   **Path Parameters**:
    *   `student_id` (string): ID sinh viên.
*   **Query Parameters**:
    *   `subject` (string, optional): Lọc theo tên hiển thị tiếng Việt của môn học (ví dụ: `"Cơ sở dữ liệu"` hoặc `"Cấu trúc dữ liệu & Giải thuật"`). Bỏ trống để lấy tất cả môn học.
*   **Response**: `StudyPlanResponse`
    *   `student_id` (string): ID sinh viên.
    *   `subject` (string, optional): Bộ lọc môn học.
    *   `scheduled` (List[ScheduledReviewItem]): Danh sách topic yếu cần ôn bắt buộc.
        *   `skill_id` (string): ID kỹ năng.
        *   `subject` (string): Môn học.
        *   `level` (string): Xếp loại năng lực (Yếu / Trung bình).
        *   `p_mastery` (float): Xác suất thành thạo hiện tại.
        *   `next_review` (string): Ngày giờ tới hạn ôn tập theo FSRS.
        *   `interval_days` (integer): Số ngày giãn cách.
        *   `stability` (float): Độ bền trí nhớ.
        *   `difficulty` (float): Độ khó.
    *   `optional` (List[OptionalReviewItem]): Danh sách topic đã vững, khuyến khích học thêm.
        *   `skill_id` (string): ID kỹ năng.
        *   `subject` (string): Môn học.
        *   `level` (string): Xếp loại năng lực (Tốt / Thành thạo).
        *   `p_mastery` (float): Xác suất thành thạo hiện tại.
        *   `last_reviewed_at` (string, optional): Thời điểm làm bài gần nhất cho topic này.
        *   `is_stale` (boolean): `true` nếu đã lâu (quá 60 ngày) không ôn tập lại.
    *   `generated_at` (string): Thời điểm tạo lộ trình.
    ```json
    {
      "student_id": "sv_9f2a4b8c",
      "subject": "Cơ sở dữ liệu",
      "scheduled": [
        {
          "skill_id": "sql_join",
          "subject": "Cơ sở dữ liệu",
          "level": "Yếu",
          "p_mastery": 0.28,
          "next_review": "2026-06-28T22:45:00",
          "interval_days": 1,
          "stability": 0.4,
          "difficulty": 6.81
        }
      ],
      "optional": [
        {
          "skill_id": "sql_basic",
          "subject": "Cơ sở dữ liệu",
          "level": "Tốt",
          "p_mastery": 0.78,
          "last_reviewed_at": "2026-06-27T20:15:00",
          "is_stale": false
        }
      ],
      "generated_at": "2026-06-27T22:36:00"
    }
    ```

---

### 3.5. Nhóm API Content — Sinh nội dung học tập cá nhân hóa & Hỏi đáp (RAG)

Sử dụng Retrieval-Augmented Generation (RAG) để truy vấn tài liệu giáo trình thật của PTIT từ Qdrant Vector DB, sau đó dùng LLM (GPT-4o-mini) để sinh bài học, bộ flashcard và đề mini-quiz cá nhân hóa theo từng topic.

#### 3.5.1. Tự động sinh nội dung học tập cá nhân hóa (Study Package)
*   **Endpoint**: `POST /api/v1/content/generate`
*   **Mô tả**: Nhận yêu cầu ôn tập một topic. Hệ thống tự động truy vấn dữ liệu giáo trình liên quan, sau đó gọi LLM để tạo ra một gói học liệu đầy đủ gồm: lý thuyết tóm tắt dạng Markdown, 10 thẻ Flashcards ôn tập nhanh và đề mini-quiz gồm 10 câu trắc nghiệm đi kèm đáp án & giải thích chi tiết.
    *   *Lưu ý*: Endpoint này thực hiện nhiều tác vụ gọi LLM ở phía backend nên thời gian phản hồi có thể kéo dài từ **30 đến 90 giây**. Phía client khuyến nghị lưu cache kết quả trong session để tránh gọi lại không cần thiết khi quay lại cùng một topic.
*   **Request Body**: `StudyPackageRequest`
    *   `student_id` (string, optional): ID sinh viên (mặc định: `"guest"`).
    *   `topic_id` (string, required): ID của topic cần sinh nội dung (định nghĩa trong `bkt_topics.json`, ví dụ `"binary_tree"`).
    ```json
    {
      "student_id": "sv_9f2a4b8c",
      "topic_id": "sql_join"
    }
    ```
*   **Response**: `StudyPackage` (200 OK)
    *   `study_notes` (string): Lý thuyết tóm tắt dạng Markdown được sinh trực tiếp từ tài liệu giáo trình gốc.
    *   `flashcards` (List[GeneratedFlashcard]): Danh sách 10 flashcard ôn tập.
        *   `front` (string): Mặt trước câu hỏi flashcard.
        *   `back` (string): Mặt sau đáp án giải thích.
        *   `tag` (string): Thẻ phân loại.
    *   `quiz` (GeneratedQuiz): Bộ đề trắc nghiệm kiểm tra.
        *   `id` (string): ID bài quiz.
        *   `topic` (string): Tên chủ đề.
        *   `questions` (List[GeneratedQuestion]): Danh sách 10 câu trắc nghiệm.
            *   `text` (string): Câu hỏi.
            *   `options` (List[string]): 4 phương án lựa chọn.
            *   `correct_index` (integer): Chỉ số đáp án đúng (0-based: 0 tương đương A, 1 tương đương B,...).
            *   `topic` (string): Tên chủ đề.
            *   `bloom_level` (string): Cấp độ nhận thức Bloom (ví dụ `remember`, `understand`, `apply`, `analyze`).
            *   `explanation` (string): Giải thích chi tiết vì sao đáp án đó đúng.
    *   `spaced_repetition_plan` (List[ReviewSessionPlan]): Đề xuất lịch ôn tiếp theo cho flashcard.
    ```json
    {
      "study_notes": "# LÝ THUYẾT VỀ SQL JOIN\n\nSQL JOIN được sử dụng để kết hợp các hàng từ hai hay nhiều bảng...",
      "flashcards": [
        {
          "front": "INNER JOIN là gì?",
          "back": "Trả về các bản ghi có giá trị trùng khớp ở cả hai bảng.",
          "tag": "DBMS"
        }
      ],
      "quiz": {
        "id": "quiz_sql_join_17195...",
        "topic": "SQL Join",
        "questions": [
          {
            "text": "Phép liên kết nào chỉ trả về các hàng khớp nhau giữa 2 bảng?",
            "options": [
              "INNER JOIN",
              "LEFT JOIN",
              "RIGHT JOIN",
              "FULL JOIN"
            ],
            "correct_index": 0,
            "topic": "SQL Join",
            "bloom_level": "remember",
            "explanation": "INNER JOIN chỉ trả về kết quả khi trường liên kết ở cả 2 bảng đều khớp nhau."
          }
        ]
      },
      "spaced_repetition_plan": []
    }
    ```

#### 3.5.2. Chatbot Hỏi đáp dựa trên Giáo trình (RAG Q&A Assistant)
*   **Endpoint**: `POST /api/v1/content/ask`
*   **Mô tả**: Trợ lý AI hỏi đáp học tập. Tiếp nhận câu hỏi tự do của sinh viên, tìm kiếm ngữ cảnh liên quan trong giáo trình lưu trên Vector DB và biên soạn câu trả lời kèm nguồn tài liệu cụ thể.
*   **Request Body**: `QARequest`
    *   `question` (string, required): Câu hỏi của sinh viên.
    *   `student_id` (string, optional): ID sinh viên (mặc định: `"guest"`).
    *   `subject` (string, optional): Môn học cụ thể để thu hẹp phạm vi tìm kiếm.
    *   `topic` (string, optional): Chủ đề cụ thể.
    *   `conversation_history` (List[dict], optional): Lịch sử hội thoại.
    ```json
    {
      "question": "Làm thế nào để phân biệt INNER JOIN và OUTER JOIN?",
      "student_id": "sv_9f2a4b8c"
    }
    ```
*   **Response**: `QAResponse` (200 OK)
    *   `answer` (string): Câu trả lời được sinh từ AI dựa trên giáo trình (định dạng Markdown).
    *   `sources` (List[string]): Các nguồn trích dẫn tài liệu tìm được trong hệ thống.
    *   `follow_up_suggestions` (List[string]): Gợi ý các câu hỏi tiếp theo có liên quan.
    ```json
    {
      "answer": "Để phân biệt INNER JOIN và OUTER JOIN:\n\n1. **INNER JOIN**: Chỉ lấy dữ liệu khớp nhau ở cả hai bảng...\n2. **OUTER JOIN**: Lấy cả các dữ liệu không khớp...",
      "sources": [
        "Giao_trinh_Co_so_du_lieu_PTIT.pdf - Trang 45"
      ],
      "follow_up_suggestions": [
        "LEFT OUTER JOIN hoạt động như thế nào?",
        "Khi nào nên sử dụng RIGHT JOIN?"
      ]
    }
    ```

---

### 3.6. Nhóm API Exam — Sinh đề thi tự động

Sử dụng LLM để sinh câu hỏi kiểm tra tự động theo môn học và độ khó khi ngân hàng câu hỏi có sẵn không đáp ứng đủ số lượng.

#### 3.6.1. Sinh câu hỏi trắc nghiệm tự động bằng LLM
*   **Endpoint**: `POST /api/v1/exam/generate`
*   **Mô tả**: Sinh danh sách câu hỏi kiểm tra trắc nghiệm theo các cấu hình tùy chọn như môn học, chủ đề, số lượng câu và độ khó.
*   **Request Body**: `ExamGenerateRequest`
    *   `subject` (string, required): Tên môn học.
    *   `topic` (string, required): Tên chủ đề/kỹ năng cần tạo câu hỏi.
    *   `num_questions` (integer, optional): Số câu hỏi cần tạo (từ 1 đến 50, mặc định: 10).
    *   `difficulty` (string, optional): Độ khó mong muốn (`easy` | `medium` | `hard`, mặc định: `medium`).
    *   `question_type` (string, optional): Dạng câu hỏi (`multiple_choice` | `true_false` | `fill_blank`, mặc định: `multiple_choice`).
    ```json
    {
      "subject": "Cơ sở dữ liệu",
      "topic": "Index",
      "num_questions": 5,
      "difficulty": "medium"
    }
    ```
*   **Response**: `ExamGenerateResponse`
    *   `subject` (string): Tên môn học.
    *   `topic` (string): Chủ đề.
    *   `questions` (List[GeneratedQuestion]): Danh sách các câu hỏi được sinh ra.
        *   `question` (string): Nội dung câu hỏi.
        *   `options` (List[string]): Các phương án lựa chọn.
        *   `correct_answer` (string): Phương án đúng.
        *   `explanation` (string): Giải thích chi tiết.
        *   `difficulty` (float): Điểm độ khó tính toán.
        *   `topic` (string): Chủ đề.
        *   `bloom_level` (string, optional): Mức phân loại nhận thức Bloom.
    *   `metadata` (dict): Siêu dữ liệu bổ sung.
    ```json
    {
      "subject": "Cơ sở dữ liệu",
      "topic": "Index",
      "questions": [
        {
          "question": "Index trong CSDL quan hệ giúp cải thiện tốc độ của thao tác nào nhiều nhất?",
          "options": [
            "Truy vấn SELECT",
            "Cập nhật UPDATE",
            "Thêm mới INSERT",
            "Xóa DELETE"
          ],
          "correct_answer": "Truy vấn SELECT",
          "explanation": "Chỉ mục (Index) được thiết kế đặc biệt để tăng tốc độ tìm kiếm và truy vấn dữ liệu.",
          "difficulty": 0.5,
          "topic": "Index",
          "bloom_level": "understand"
        }
      ],
      "metadata": {}
    }
    ```
