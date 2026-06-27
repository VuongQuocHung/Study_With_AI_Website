1. User 

```json
{
  "_id": ObjectId,
  "email": "string (unique)",
  "password": "string",
  "full_name": "string",
  "role": "student | teacher | admin",
  "is_active": true,
  "timezone": "Asia/Ho_Chi_Minh",
  "created_at": ISODate,
  "updated_at": ISODate,
  "last_login_at": ISODate
}

Index: { email: 1 } unique.
```


2. Courses
```json
{
  "_id": ObjectId,
  "name": "Cấu trúc dữ liệu & giải thuật",
  "owner_id": ObjectId,
  "is_published": true,
  "created_at": ISODate
}
```

3. Enrollments
```json
{
  "_id": ObjectId,
  "user_id": ObjectId,
  "course_id": ObjectId,
  "role_in_course": "student | ta",
  "status": "active | dropped",
  "enrolled_at": ISODate,
  "last_accessed_at": ISODate,

  "progress": {
    "topics_total": 12,
    "topics_started": 9,
    "topics_mastered": 4,
    "avg_p_know": 0.62,
    "completion_percent": 75,
    "computed_at": ISODate
  }
}
Index: { user_id: 1, course_id: 1 } unique.
```

4. Topics
```json
{
  "_id": ObjectId,
  "course_id": ObjectId,
  "name": "Cây nhị phân",
  "bkt_default_params": {
    "p_init": 0.3,
    "p_transit": 0.15,
    "p_slip": 0.1,
    "p_guess": 0.2
  },
  "created_at": ISODate
}

Index: { course_id: 1 }.
```

5.Questions
```json
{
  "_id": ObjectId,
  "course_id": ObjectId,
  "topic_ids": [ObjectId],         // 1 hoặc nhiều topic mà câu hỏi này kiểm tra
  "primary_topic_id": ObjectId,    // topic chính — quyết định câu này thuộc block ôn tập của topic nào
  "type": "single_choice | true_false | multiple_choice",
  "stem": "Cây nhị phân tìm kiếm (BST) có độ phức tạp tìm kiếm trung bình là?",
  "options": [
    { "id": "A", "text": "O(1)" },
    { "id": "B", "text": "O(log n)" },
    { "id": "C", "text": "O(n)" },
    { "id": "D", "text": "O(n log n)" }
  ],
  "correct_option_ids": ["B"],     // single_choice & true_false: đúng 1 phần tử; multiple_choice: nhiều phần tử
  "explanation": "string | null",
  "content_difficulty": "easy | medium | hard",
  "is_active": true,
  "created_by": ObjectId,
  "created_at": ISODate
}
```

giải thích ở mục 5 về các dạng câu hỏi khác

```json
{
  "type": "single_choice",
  "stem": "Độ phức tạp tìm kiếm trung bình của BST là?",
  "options": [
    { "id": "A", "text": "O(1)" },
    { "id": "B", "text": "O(log n)" },
    { "id": "C", "text": "O(n)" },
    { "id": "D", "text": "O(n log n)" }
  ],
  "correct_option_ids": ["B"]
}



{
  "type": "true_false",
  "stem": "BST luôn đảm bảo độ cao O(log n) trong mọi trường hợp.",
  "options": [
    { "id": "true", "text": "Đúng" },
    { "id": "false", "text": "Sai" }
  ],
  "correct_option_ids": ["false"]
}


{
  "type": "multiple_choice",
  "stem": "Thuật toán nào sau đây có độ phức tạp trung bình O(n log n)?",
  "options": [
    { "id": "A", "text": "Quick Sort" },
    { "id": "B", "text": "Bubble Sort" },
    { "id": "C", "text": "Merge Sort" },
    { "id": "D", "text": "Selection Sort" }
  ],
  "correct_option_ids": ["A", "C"]
}
```

6. Users_topic_states
```json
{
  "_id": ObjectId,
  "user_id": ObjectId,
  "topic_id": ObjectId,      // ví dụ "Cây nhị phân"
  "course_id": ObjectId,

  "bkt": {
    "p_know": 0.91,
    "mastery_level": "excellent",   // weak | average | good | very_good | excellent — suy ra từ p_know theo ngưỡng
    "p_init": 0.3,
    "p_transit": 0.15,
    "p_slip": 0.1,
    "p_guess": 0.2,
    "num_observations": 23
  },

  "fsrs": {
    "state": "new | learning | review | relearning",
    "difficulty": 5.2,
    "stability": 12.4,
    "retrievability": 0.91,     // cache tại last_review_at, tính lại runtime khi hiển thị
    "reps": 6,
    "lapses": 1,
    "scheduled_days": 9,
    "elapsed_days": 8,
    "last_review_at": ISODate,
    "due_at": ISODate
  },

  "is_review_optional": true,   // true khi mastery_level ∈ {very_good, excellent} — vẫn due nhưng KHÔNG bắt buộc ôn, ưu tiên thấp hơn topic yếu/trung bình/khá
  "updated_at": ISODate
}
```

7. Question_attempts
```json
{
  "_id": ObjectId,
  "user_id": ObjectId,
  "question_id": ObjectId,
  "topic_ids": [ObjectId],
  "course_id": ObjectId,
  "topic_review_event_id": ObjectId,
  "is_correct": true,
  "selected_option_ids": ["B"],        // luôn là array
  "response_time_ms": 4200,
  "bkt_updates": [
    { "topic_id": ObjectId, "p_know_before": 0.68, "p_know_after": 0.71 },
    { "topic_id": ObjectId, "p_know_before": 0.55, "p_know_after": 0.60 }
  ],
  "answered_at": ISODate
}

Index: { user_id: 1, answered_at: -1 }; { topic_review_event_id: 1 }; { question_id: 1 }.
```

8. Topic_review_events

```json 
{
  "_id": ObjectId,
  "user_id": ObjectId,
  "topic_id": ObjectId,
  "course_id": ObjectId,
  "session_id": ObjectId,

  "questions_total": 6,
  "questions_correct": 5,
  "accuracy": 0.83,
  "avg_response_time_ms": 5100,

  "suggested_rating": 3,
  "final_rating": 3,         // 1=Again, 2=Hard, 3=Good, 4=Easy

  "fsrs_before": { "state": "review", "difficulty": 5.0, "stability": 9.1 },
  "fsrs_after":  { "state": "review", "difficulty": 5.2, "stability": 12.4, "due_at": ISODate, "scheduled_days": 9 },

  "started_at": ISODate,
  "completed_at": ISODate
}
```

9. Study_sessions

```json 
{
  "_id": ObjectId,
  "user_id": ObjectId,
  "course_id": ObjectId,
  "mode": "due_review | weak_topics | mock_exam",
  "topic_ids_covered": [ObjectId],
  "started_at": ISODate,
  "ended_at": ISODate
}
```

10. Exams
```json 
{
  "_id": ObjectId,
  "course_id": ObjectId,
  "name": "Thi cuối kỳ",
  "type": "real | mock",              // real = đề thật (1 lần), mock = luyện tập (nhiều lần)
  "allow_multiple_attempts": false,   // true với mock, false với đề thật
  "time_limit_minutes": 90,           // null nếu không giới hạn giờ
  "exam_date": ISODate,
  "question_ids": [ObjectId],         // danh sách câu hỏi của đề (thứ tự cố định)
  "topic_weights": [ { "topic_id": ObjectId, "weight": 0.3 } ],
  "created_by": ObjectId
}
```

11. Exam_attempts

```json
{
  "_id": ObjectId,
  "user_id": ObjectId,
  "exam_id": ObjectId,
  "course_id": ObjectId,

  "attempt_number": 1,                // đề thật luôn = 1, mock có thể > 1
  "status": "in_progress | submitted | timed_out",

  "score": 7.5,
  "total_questions": 30,
  "correct_count": 22,
  "accuracy": 0.73,

  "answers": [
    {
      "question_id": ObjectId,
      "topic_ids": [ObjectId],            // copy từ question tại thời điểm thi
      "correct_option_ids": ["B"],        // đáp án thật — copy từ question tại thời điểm thi
      "selected_option_ids": ["B"],       // đáp án sinh viên chọn — luôn là array
      "is_correct": true,
      "response_time_ms": 38000
    }
  ],

  "started_at": ISODate,
  "submitted_at": ISODate,
  "duration_ms": 2700000
}
```


# tạm bỏ


12. Exam_readline
Dự báo mức độ sẵn sàng thi và điểm dự kiến
```json 
{
  "_id": ObjectId,
  "user_id": ObjectId,
  "course_id": ObjectId,
  "exam_id": ObjectId,
  "computed_at": ISODate,
  "overall_readiness_score": 78,
  "topic_breakdown": [
    {
      "topic_id": ObjectId,
      "p_know": 0.74,
      "mastery_level": "good",
      "retrievability": 0.91,
      "is_review_optional": false
    }
  ],
  "predicted_score_range": { "min": 6.5, "max": 8.0 },
  "ai_recommendation": "string (LLM tóm tắt — chưa quyết định giữ hay bỏ)"
}
```

13. notifications

```json 
{
  "_id": ObjectId,
  "user_id": ObjectId,
  "type": "due_reminder | exam_alert | weak_topic_alert",
  "title": "string",
  "body": "string",
  "send_at": ISODate,
  "sent": false,
  "read": false,
  "created_at": ISODate
}
```

14. refresh_tokens

```json 
{
  "_id": ObjectId,
  "user_id": ObjectId,
  "token_hash": "string",
  "expires_at": ISODate,
  "revoked": false,
  "created_at": ISODate
}
```





nháp
```json
Chunk(id='18636e67-40d8-4244-97c4-3ae6ccf42c1e',
        content='Mô tả các thành phần nằm trong các vùng khác nhau của Lớp: '
                'private và public.  \n'
                'Giới thiệu một số ngôn ngữ lập trình hướng đối tượng thông '
                'dụng hiện nay: C++, .NET, Java.',
        section_title='TỔNG KẾT CHƯƠNG 2',
        parent_id='bcb5c56d-4016-4e53-b05e-02af3bd23cd9',
        doc_id='test.md',
        metadata={'filename': 'test.md',
                  'filepath': '/home/nguyen-thanh-dat/Documents/VinUni/C2-App-164/ai-service/src/modules/content/ingestion/test.md',
                  'folder_name': 'ingestion',
                  'section_title': 'TỔNG KẾT CHƯƠNG 2'})])
Chunk thứ 84: 
(Chunk(id='f6fc145f-a3f9-4e5f-9b3b-60ab55702446',
       content='## CÂU HỎI VÀ BÀI TẬP CHƯƠNG 2  \n'
               'Trong số các nhận định sau, cái nào đúng, cái nào sai: Đối '
               'tượng là một thực thể cụ thể, tồn tại thực tế trong các ứng '
               'dụng. Đối tượng là một thể hiện cụ thể của Lớp. Lớp là một '
               'khái niệm trừu tượng dùng để biểu diễn các Đối tượng. Lớp là '
               'một sự trừu tượng hoá của Đối tượng. Lớp và Đối tượng có bản '
               'chất giống nhau. Trừu tượng hoá đối tượng theo chức năng tạo '
               'ra các thuộc tính của lớp. Trừu tượng hoá đối tượng theo chức '
               'năng tạo ra các phương thức của lớp. Trừu tượng hoá đối tượng '
               'theo dữ liệu tạo ra các thuộc tính của lớp. Trừu tượng hoá đối '
               'tượng theo dữ liệu tạo ra các phương thức của lớp. Kế thừa cho '
               'phép hạn chế sự trùng lặp mã nguồn. Kế thừa cho phép tăng khả '
               'năng sử dụng lại mã nguồn. Đóng gói hạn chế khả năng truy nhập '
               'dữ liệu. Đóng gói hạn chế việc phải sửa đổi mã nguồn. Đa hình '
               'cho phép thực hiện cùng một thao tác trên nhiều đối tượng khác '
               'nhau. Liệt kê tất cả các thuộc tính và hành động của đối tượng '
               'Xe ô tô. Đề xuất lớp Car (Ô tô). Liệt kê tất cả các thuộc tính '
               'và hành động của đối tượng Xe buýt. Đề xuất lớp Bus. Từ hai '
               'lớp Car và Bus của bài 2 và bài 3. Đề xuất một lớp Động cơ '
               '(Engine) cho hai  \n'
               'lớp trên kế thừa, để tránh trùng lặp dữ liệu giữa hai lớp Car '
               'và Bus.',
       section_title='CÂU HỎI VÀ BÀI TẬP CHƯƠNG 2',
       parent_id=None,
       doc_id='test.md',
       metadata={'filename': 'test.md',
                 'filepath': '/home/nguyen-thanh-dat/Documents/VinUni/C2-App-164/ai-service/src/modules/content/ingestion/test.md',
                 'folder_name': 'ingestion',
                 'section_title': 'CÂU HỎI VÀ BÀI TẬP CHƯƠNG 2'}),
 [Chunk(id='e7da401f-4f74-4385-a684-b59a8a9259f4',
        content='## CÂU HỎI VÀ BÀI TẬP CHƯƠNG 2',
        section_title='CÂU HỎI VÀ BÀI TẬP CHƯƠNG 2',
        parent_id='f6fc145f-a3f9-4e5f-9b3b-60ab55702446',
        doc_id='test.md',
        metadata={'filename': 'test.md',
                  'filepath': '/home/nguyen-thanh-dat/Documents/VinUni/C2-App-164/ai-service/src/modules/content/ingestion/test.md',
                  'folder_name': 'ingestion',
                  'section_title': 'CÂU HỎI VÀ BÀI TẬP CHƯƠNG 2'}),
  Chunk(id='ff510d69-1d30-43c4-9ada-a9149b3f09c6',
        content='Trong số các nhận định sau, cái nào đúng, cái nào sai: Đối '
                'tượng là một thực thể cụ thể, tồn tại thực tế trong các ứng '
                'dụng. Đối tượng là một thể hiện cụ thể của Lớp. Lớp là một '
                'khái niệm trừu tượng dùng để biểu diễn các Đối tượng. Lớp là '
                'một sự trừu tượng hoá của Đối tượng. Lớp và Đối tượng có bản '
                'chất giống nhau. Trừu tượng hoá đối tượng theo chức năng tạo '
                'ra các thuộc tính của lớp. Trừu tượng hoá đối tượng theo chức '
                'năng tạo ra các phương thức của lớp',
        section_title='CÂU HỎI VÀ BÀI TẬP CHƯƠNG 2',
        parent_id='f6fc145f-a3f9-4e5f-9b3b-60ab55702446',
        doc_id='test.md',
        metadata={'filename': 'test.md',
                  'filepath': '/home/nguyen-thanh-dat/Documents/VinUni/C2-App-164/ai-service/src/modules/content/ingestion/test.md',
                  'folder_name': 'ingestion',
                  'section_title': 'CÂU HỎI VÀ BÀI TẬP CHƯƠNG 2'}),
  Chunk(id='97906dc6-a1d3-47c9-bea6-7236aa0386ec',
        content='. Trừu tượng hoá đối tượng theo chức năng tạo ra các phương '
                'thức của lớp. Trừu tượng hoá đối tượng theo dữ liệu tạo ra '
                'các thuộc tính của lớp. Trừu tượng hoá đối tượng theo dữ liệu '
                'tạo ra các phương thức của lớp. Kế thừa cho phép hạn chế sự '
                'trùng lặp mã nguồn. Kế thừa cho phép tăng khả năng sử dụng '
                'lại mã nguồn. Đóng gói hạn chế khả năng truy nhập dữ liệu. '
                'Đóng gói hạn chế việc phải sửa đổi mã nguồn. Đa hình cho phép '
                'thực hiện cùng một thao tác trên nhiều đối tượng khác nhau',
        section_title='CÂU HỎI VÀ BÀI TẬP CHƯƠNG 2',
        parent_id='f6fc145f-a3f9-4e5f-9b3b-60ab55702446',
        doc_id='test.md',
        metadata={'filename': 'test.md',
                  'filepath': '/home/nguyen-thanh-dat/Documents/VinUni/C2-App-164/ai-service/src/modules/content/ingestion/test.md',
                  'folder_name': 'ingestion',
                  'section_title': 'CÂU HỎI VÀ BÀI TẬP CHƯƠNG 2'}),
  Chunk(id='80d5e7c2-484f-46ab-9709-ca769467c9a9',
        content='. Đa hình cho phép thực hiện cùng một thao tác trên nhiều đối '
                'tượng khác nhau. Liệt kê tất cả các thuộc tính và hành động '
                'của đối tượng Xe ô tô. Đề xuất lớp Car (Ô tô). Liệt kê tất cả '
                'các thuộc tính và hành động của đối tượng Xe buýt. Đề xuất '
                'lớp Bus. Từ hai lớp Car và Bus của bài 2 và bài 3. Đề xuất '
                'một lớp Động cơ (Engine) cho hai',
        section_title='CÂU HỎI VÀ BÀI TẬP CHƯƠNG 2',
        parent_id='f6fc145f-a3f9-4e5f-9b3b-60ab55702446',
        doc_id='test.md',
        metadata={'filename': 'test.md',
                  'filepath': '/home/nguyen-thanh-dat/Documents/VinUni/C2-App-164/ai-service/src/modules/content/ingestion/test.md',
                  'folder_name': 'ingestion',
                  'section_title': 'CÂU HỎI VÀ BÀI TẬP CHƯƠNG 2'}),
  Chunk(id='95218aa9-00fc-461d-9d51-3b8bde090102',
        content='lớp trên kế thừa, để tránh trùng lặp dữ liệu giữa hai lớp Car '
                'và Bus.',
        section_title='CÂU HỎI VÀ BÀI TẬP CHƯƠNG 2',
        parent_id='f6fc145f-a3f9-4e5f-9b3b-60ab55702446',
        doc_id='test.md',
        metadata={'filename': 'test.md',
                  'filepath': '/home/nguyen-thanh-dat/Documents/VinUni/C2-App-164/ai-service/src/modules/content/ingestion/test.md',
                  'folder_name': 'ingestion',
                  'section_title': 'CÂU HỎI VÀ BÀI TẬP CHƯƠNG 2'})])
```


nháp
```
Chunk thứ 83: 
(Chunk(id='d562caf4-365a-4006-b7e3-cb2567228eea',
       content='## TỔNG KẾT CHƯƠNG 2  \n'
               'Nội dung chương 2 đã trình bày một số khái niệm cơ bản của lập '
               'trình hướng đối tượng:  \n'
               'Khái niệm đối tượng, dùng để chỉ các thực thể tồn tại thực tế '
               'trong các ứng dụng hướng đối tượng.  \n'
               'Khái niệm lớp, một sự trừu tượng hoá của đối tượng, dùng để '
               'biểu diễn đối tượng trong lập trình hướng đối tượng. Các thành '
               'phần của lớp là thuộc tính (dữ liệu) và phương thức (hành '
               'động).  \n'
               'Quá trình trừu tượng hoá theo chức năng để hình thành các '
               'phương thức của lớp, thể hiện các hoạt động của đối tượng.  \n'
               'Quá trình trừu tượng hoá theo dữ liệu để hình thành các thuộc '
               'tính của lớp, biểu diễn các thuộc tính tương ứng của đối '
               'tượng.  \n'
               'Khái niệm kế thừa trong lập trình hướng đối tượng, nhằm hạn '
               'chế việc trùng lặp mã nguồn và tăng khả năng sử dụng lại mã '
               'nguồn của chương trình.  \n'
               'Khái niệm đóng gói trong lập trình hướng đối tượng, nhằm hạn '
               'chế tối đa sự thay đổi mã nguồn. Chỉ cần thay đổi trong phương '
               'thức, các chương trình bên ngoài có sử dụng phương thức đó '
               'không cần phải thay đổi.  \n'
               'Khái niệm đa hình, cho phép gọi cùng một phương thức, nhưng '
               'với các đối tượng khác nhau sẽ có hiệu quả khác nhau.  \n'
               'So sánh Lớp và Cấu trúc trên các khía cạnh khác nhau: khái '
               'niệm, mục đích, chức năng và ưu nhược điểm.  \n'
               'Mô tả các thành phần nằm trong các vùng khác nhau của Lớp: '
               'private và public.  \n'
               'Giới thiệu một số ngôn ngữ lập trình hướng đối tượng thông '
               'dụng hiện nay: C++, .NET, Java.',
       section_title='TỔNG KẾT CHƯƠNG 2',
       parent_id=None,
       doc_id='test.md',
       metadata={'bloom_level': 'hiểu',
                 'difficulty_level': 'medium',
                 'filename': 'test.md',
                 'filepath': '/home/nguyen-thanh-dat/Documents/VinUni/C2-App-164/ai-service/src/modules/content/ingestion/test.md',
                 'id_subject': 'ingestion',
                 'section_title': 'TỔNG KẾT CHƯƠNG 2',
                 'subject': 'Lập trình hướng đối tượng',
                 'topics': ['Đối tượng',
                            'Lớp',
                            'Trừu tượng hoá',
                            'Kế thừa',
                            'Đóng gói',
                            'Đa hình',
                            'So sánh Lớp và Cấu trúc',
                            'Ngôn ngữ lập trình hướng đối tượng']}),
 [Chunk(id='a937bc98-73e2-4d94-9b3e-cb8b381a0de1',
        content='## TỔNG KẾT CHƯƠNG 2  \n'
                'Nội dung chương 2 đã trình bày một số khái niệm cơ bản của '
                'lập trình hướng đối tượng:  \n'
                'Khái niệm đối tượng, dùng để chỉ các thực thể tồn tại thực tế '
                'trong các ứng dụng hướng đối tượng.  \n'
                'Khái niệm lớp, một sự trừu tượng hoá của đối tượng, dùng để '
                'biểu diễn đối tượng trong lập trình hướng đối tượng. Các '
                'thành phần của lớp là thuộc tính (dữ liệu) và phương thức '
                '(hành động).',
        section_title='TỔNG KẾT CHƯƠNG 2',
        parent_id='d562caf4-365a-4006-b7e3-cb2567228eea',
        doc_id='test.md',
        metadata={'bloom_level': 'ghi nhớ',
                  'difficulty_level': 'easy',
                  'filename': 'test.md',
                  'filepath': '/home/nguyen-thanh-dat/Documents/VinUni/C2-App-164/ai-service/src/modules/content/ingestion/test.md',
                  'id_subject': 'ingestion',
                  'section_title': 'TỔNG KẾT CHƯƠNG 2',
                  'subject': 'Lập trình hướng đối tượng',
                  'topics': ['Đối tượng', 'Lớp', 'Thuộc tính', 'Phương thức']}),
  Chunk(id='79f0d3a2-94e6-434d-9e3a-80557008b4d4',
        content='Quá trình trừu tượng hoá theo chức năng để hình thành các '
                'phương thức của lớp, thể hiện các hoạt động của đối tượng.  \n'
                'Quá trình trừu tượng hoá theo dữ liệu để hình thành các thuộc '
                'tính của lớp, biểu diễn các thuộc tính tương ứng của đối '
                'tượng.  \n'
                'Khái niệm kế thừa trong lập trình hướng đối tượng, nhằm hạn '
                'chế việc trùng lặp mã nguồn và tăng khả năng sử dụng lại mã '
                'nguồn của chương trình.',
        section_title='TỔNG KẾT CHƯƠNG 2',
        parent_id='d562caf4-365a-4006-b7e3-cb2567228eea',
        doc_id='test.md',
        metadata={'bloom_level': 'hiểu',
                  'difficulty_level': 'medium',
                  'filename': 'test.md',
                  'filepath': '/home/nguyen-thanh-dat/Documents/VinUni/C2-App-164/ai-service/src/modules/content/ingestion/test.md',
                  'id_subject': 'ingestion',
                  'section_title': 'TỔNG KẾT CHƯƠNG 2',
                  'subject': 'Lập trình hướng đối tượng',
                  'topics': ['Trừu tượng hoá',
                             'Phương thức của lớp',
                             'Thuộc tính của lớp',
                             'Kế thừa']}),
  Chunk(id='f0cfc78f-2c76-490f-872a-67bd64141e71',
        content='Khái niệm đóng gói trong lập trình hướng đối tượng, nhằm hạn '
                'chế tối đa sự thay đổi mã nguồn. Chỉ cần thay đổi trong '
                'phương thức, các chương trình bên ngoài có sử dụng phương '
                'thức đó không cần phải thay đổi.  \n'
                'Khái niệm đa hình, cho phép gọi cùng một phương thức, nhưng '
                'với các đối tượng khác nhau sẽ có hiệu quả khác nhau.  \n'
                'So sánh Lớp và Cấu trúc trên các khía cạnh khác nhau: khái '
                'niệm, mục đích, chức năng và ưu nhược điểm.',
        section_title='TỔNG KẾT CHƯƠNG 2',
        parent_id='d562caf4-365a-4006-b7e3-cb2567228eea',
        doc_id='test.md',
        metadata={'bloom_level': 'hiểu',
                  'difficulty_level': 'medium',
                  'filename': 'test.md',
                  'filepath': '/home/nguyen-thanh-dat/Documents/VinUni/C2-App-164/ai-service/src/modules/content/ingestion/test.md',
                  'id_subject': 'ingestion',
                  'section_title': 'TỔNG KẾT CHƯƠNG 2',
                  'subject': 'Lập trình hướng đối tượng',
                  'topics': ['Đóng gói', 'Đa hình', 'So sánh Lớp và Cấu trúc']}),
  Chunk(id='51e6724e-21f6-40c9-b6b6-ee3f20785eae',
        content='Mô tả các thành phần nằm trong các vùng khác nhau của Lớp: '
                'private và public.  \n'
                'Giới thiệu một số ngôn ngữ lập trình hướng đối tượng thông '
                'dụng hiện nay: C++, .NET, Java.',
        section_title='TỔNG KẾT CHƯƠNG 2',
        parent_id='d562caf4-365a-4006-b7e3-cb2567228eea',
        doc_id='test.md',
        metadata={'bloom_level': 'hiểu',
                  'difficulty_level': 'medium',
                  'filename': 'test.md',
                  'filepath': '/home/nguyen-thanh-dat/Documents/VinUni/C2-App-164/ai-service/src/modules/content/ingestion/test.md',
                  'id_subject': 'ingestion',
                  'section_title': 'TỔNG KẾT CHƯƠNG 2',
                  'subject': 'Lập trình hướng đối tượng',
                  'topics': ['Lớp',
                             'Thành phần private',
                             'Thành phần public',
                             'Ngôn ngữ lập trình hướng đối tượng',
                             'C++',
                             '.NET',
                             'Java']})])
Chunk thứ 84: 
(Chunk(id='a065bcf7-4b00-4ae0-8f24-589f8536ece2',
       content='## CÂU HỎI VÀ BÀI TẬP CHƯƠNG 2  \n'
               'Trong số các nhận định sau, cái nào đúng, cái nào sai: Đối '
               'tượng là một thực thể cụ thể, tồn tại thực tế trong các ứng '
               'dụng. Đối tượng là một thể hiện cụ thể của Lớp. Lớp là một '
               'khái niệm trừu tượng dùng để biểu diễn các Đối tượng. Lớp là '
               'một sự trừu tượng hoá của Đối tượng. Lớp và Đối tượng có bản '
               'chất giống nhau. Trừu tượng hoá đối tượng theo chức năng tạo '
               'ra các thuộc tính của lớp. Trừu tượng hoá đối tượng theo chức '
               'năng tạo ra các phương thức của lớp. Trừu tượng hoá đối tượng '
               'theo dữ liệu tạo ra các thuộc tính của lớp. Trừu tượng hoá đối '
               'tượng theo dữ liệu tạo ra các phương thức của lớp. Kế thừa cho '
               'phép hạn chế sự trùng lặp mã nguồn. Kế thừa cho phép tăng khả '
               'năng sử dụng lại mã nguồn. Đóng gói hạn chế khả năng truy nhập '
               'dữ liệu. Đóng gói hạn chế việc phải sửa đổi mã nguồn. Đa hình '
               'cho phép thực hiện cùng một thao tác trên nhiều đối tượng khác '
               'nhau. Liệt kê tất cả các thuộc tính và hành động của đối tượng '
               'Xe ô tô. Đề xuất lớp Car (Ô tô). Liệt kê tất cả các thuộc tính '
               'và hành động của đối tượng Xe buýt. Đề xuất lớp Bus. Từ hai '
               'lớp Car và Bus của bài 2 và bài 3. Đề xuất một lớp Động cơ '
               '(Engine) cho hai  \n'
               'lớp trên kế thừa, để tránh trùng lặp dữ liệu giữa hai lớp Car '
               'và Bus.',
       section_title='CÂU HỎI VÀ BÀI TẬP CHƯƠNG 2',
       parent_id=None,
       doc_id='test.md',
       metadata={'bloom_level': 'áp dụng',
                 'difficulty_level': 'medium',
                 'filename': 'test.md',
                 'filepath': '/home/nguyen-thanh-dat/Documents/VinUni/C2-App-164/ai-service/src/modules/content/ingestion/test.md',
                 'id_subject': 'ingestion',
                 'section_title': 'CÂU HỎI VÀ BÀI TẬP CHƯƠNG 2',
                 'subject': 'Lập trình hướng đối tượng',
                 'topics': ['Đối tượng',
                            'Lớp',
                            'Trừu tượng hóa',
                            'Kế thừa',
                            'Đóng gói',
                            'Đa hình']}),
 [Chunk(id='440e5cad-f4d4-4a91-85f4-44086f7e702a',
        content='## CÂU HỎI VÀ BÀI TẬP CHƯƠNG 2',
        section_title='CÂU HỎI VÀ BÀI TẬP CHƯƠNG 2',
        parent_id='a065bcf7-4b00-4ae0-8f24-589f8536ece2',
        doc_id='test.md',
        metadata={'bloom_level': 'ghi nhớ',
                  'difficulty_level': 'easy',
                  'filename': 'test.md',
                  'filepath': '/home/nguyen-thanh-dat/Documents/VinUni/C2-App-164/ai-service/src/modules/content/ingestion/test.md',
                  'id_subject': 'ingestion',
                  'section_title': 'CÂU HỎI VÀ BÀI TẬP CHƯƠNG 2',
                  'subject': 'Chưa xác định',
                  'topics': []}),
  Chunk(id='43843af2-ed7e-4bde-9f5c-34cd993ed553',
        content='Trong số các nhận định sau, cái nào đúng, cái nào sai: Đối '
                'tượng là một thực thể cụ thể, tồn tại thực tế trong các ứng '
                'dụng. Đối tượng là một thể hiện cụ thể của Lớp. Lớp là một '
                'khái niệm trừu tượng dùng để biểu diễn các Đối tượng. Lớp là '
                'một sự trừu tượng hoá của Đối tượng. Lớp và Đối tượng có bản '
                'chất giống nhau. Trừu tượng hoá đối tượng theo chức năng tạo '
                'ra các thuộc tính của lớp. Trừu tượng hoá đối tượng theo chức '
                'năng tạo ra các phương thức của lớp',
        section_title='CÂU HỎI VÀ BÀI TẬP CHƯƠNG 2',
        parent_id='a065bcf7-4b00-4ae0-8f24-589f8536ece2',
        doc_id='test.md',
        metadata={'bloom_level': 'hiểu',
                  'difficulty_level': 'medium',
                  'filename': 'test.md',
                  'filepath': '/home/nguyen-thanh-dat/Documents/VinUni/C2-App-164/ai-service/src/modules/content/ingestion/test.md',
                  'id_subject': 'ingestion',
                  'section_title': 'CÂU HỎI VÀ BÀI TẬP CHƯƠNG 2',
                  'subject': 'Lập trình hướng đối tượng',
                  'topics': ['Đối tượng',
                             'Lớp',
                             'Trừu tượng hóa',
                             'Thuộc tính',
                             'Phương thức']}),
  Chunk(id='0bae2bbc-7337-4f7d-a659-85222a9553d9',
        content='. Trừu tượng hoá đối tượng theo chức năng tạo ra các phương '
                'thức của lớp. Trừu tượng hoá đối tượng theo dữ liệu tạo ra '
                'các thuộc tính của lớp. Trừu tượng hoá đối tượng theo dữ liệu '
                'tạo ra các phương thức của lớp. Kế thừa cho phép hạn chế sự '
                'trùng lặp mã nguồn. Kế thừa cho phép tăng khả năng sử dụng '
                'lại mã nguồn. Đóng gói hạn chế khả năng truy nhập dữ liệu. '
                'Đóng gói hạn chế việc phải sửa đổi mã nguồn. Đa hình cho phép '
                'thực hiện cùng một thao tác trên nhiều đối tượng khác nhau',
        section_title='CÂU HỎI VÀ BÀI TẬP CHƯƠNG 2',
        parent_id='a065bcf7-4b00-4ae0-8f24-589f8536ece2',
        doc_id='test.md',
        metadata={'bloom_level': 'hiểu',
                  'difficulty_level': 'medium',
                  'filename': 'test.md',
                  'filepath': '/home/nguyen-thanh-dat/Documents/VinUni/C2-App-164/ai-service/src/modules/content/ingestion/test.md',
                  'id_subject': 'ingestion',
                  'section_title': 'CÂU HỎI VÀ BÀI TẬP CHƯƠNG 2',
                  'subject': 'Lập trình hướng đối tượng',
                  'topics': ['Trừu tượng hoá',
                             'Kế thừa',
                             'Đóng gói',
                             'Đa hình']}),
  Chunk(id='2c69fc44-6a4a-4396-a5a7-08422384fe6a',
        content='. Đa hình cho phép thực hiện cùng một thao tác trên nhiều đối '
                'tượng khác nhau. Liệt kê tất cả các thuộc tính và hành động '
                'của đối tượng Xe ô tô. Đề xuất lớp Car (Ô tô). Liệt kê tất cả '
                'các thuộc tính và hành động của đối tượng Xe buýt. Đề xuất '
                'lớp Bus. Từ hai lớp Car và Bus của bài 2 và bài 3. Đề xuất '
                'một lớp Động cơ (Engine) cho hai',
        section_title='CÂU HỎI VÀ BÀI TẬP CHƯƠNG 2',
        parent_id='a065bcf7-4b00-4ae0-8f24-589f8536ece2',
        doc_id='test.md',
        metadata={'bloom_level': 'áp dụng',
                  'difficulty_level': 'medium',
                  'filename': 'test.md',
                  'filepath': '/home/nguyen-thanh-dat/Documents/VinUni/C2-App-164/ai-service/src/modules/content/ingestion/test.md',
                  'id_subject': 'ingestion',
                  'section_title': 'CÂU HỎI VÀ BÀI TẬP CHƯƠNG 2',
                  'subject': 'Lập trình hướng đối tượng',
                  'topics': ['Đa hình',
                             'Lớp và đối tượng',
                             'Thuộc tính và hành động',
                             'Thiết kế lớp']}),
  Chunk(id='f3bd1359-79e7-4ebf-8199-65def7ee03f6',
        content='lớp trên kế thừa, để tránh trùng lặp dữ liệu giữa hai lớp Car '
                'và Bus.',
        section_title='CÂU HỎI VÀ BÀI TẬP CHƯƠNG 2',
        parent_id='a065bcf7-4b00-4ae0-8f24-589f8536ece2',
        doc_id='test.md',
        metadata={'bloom_level': 'áp dụng',
                  'difficulty_level': 'medium',
                  'filename': 'test.md',
                  'filepath': '/home/nguyen-thanh-dat/Documents/VinUni/C2-App-164/ai-service/src/modules/content/ingestion/test.md',
                  'id_subject': 'ingestion',
                  'section_title': 'CÂU HỎI VÀ BÀI TẬP CHƯƠNG 2',
                  'subject': 'Chưa xác định',
                  'topics': ['Kế thừa',
                             'Lập trình hướng đối tượng',
                             'Tránh trùng lặp dữ liệu']})])
```