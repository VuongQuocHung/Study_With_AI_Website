# Pipeline BKT → FSRS: lộ trình ôn tập cá nhân hóa

Tài liệu mô tả luồng dữ liệu từ lúc sinh viên **nộp bài thi** → **BKT** cập nhật mức
nắm vững → **FSRS** lập lịch ôn → frontend hiển thị **lộ trình ôn tập**. Tất cả state
lưu trong **MongoDB Atlas**, collection `user_topic_states` (nhánh `bkt` + `fsrs`).

Đọc kèm code:
- `ai-service/src/modules/bkt/` — `model.py` (công thức), `tracker.py` (xử lý attempt), `repository.py`
- `ai-service/src/modules/fsrs/` — `scheduler.py` (thuật toán), `service.py`, `repository.py`, `models.py`
- `ai-service/src/api/bkt_router.py`, `fsrs_router.py`
- `backend/controllers/course.controller.js` — nơi kích hoạt pipeline (`submitExam`)

Tham chiếu: [`architecture.md`](architecture.md) · [`api/api.md`](api/api.md).

---

## 1. Hai mô hình, hai câu hỏi khác nhau

- **BKT** (Bayesian Knowledge Tracing) trả lời: *"sinh viên hiểu topic này đến mức
  nào?"* — xác suất `p_know ∈ [0,1]`, cập nhật bằng định lý Bayes sau mỗi câu trả lời.
- **FSRS** (Free Spaced Repetition Scheduler) trả lời: *"bao giờ nên ôn lại để không
  quên?"* — dựa trên forgetting curve (`stability`, `difficulty`, `retrievability`),
  cần một `rating` (again/hard/good/easy) mỗi lần ôn.

BKT không tự sinh `rating` cho FSRS, và FSRS không hiểu "topic yếu/khá". Cầu nối giữa
hai bên **không còn là một module** (`bkt_bridge` cũ đã bỏ) mà là **hai lời gọi API
nối tiếp** do backend phát ra sau khi chấm bài:

```
POST /api/v1/bkt/exam-attempts/{id}/process   → cập nhật user_topic_states.bkt
POST /api/v1/fsrs/initialize-from-bkt          → đọc mastery_level, khởi tạo .fsrs
```

`FSRSService.initialize_from_bkt()` chính là lớp "dịch": đọc `mastery_level` mà BKT
vừa ghi rồi đưa từng topic vào hàng đợi ôn gần/xa.

---

## 2. State lưu ở đâu — `user_topic_states`

Mỗi document = một cặp (user, topic), khóa duy nhất `{user_id, topic_id}`:

```jsonc
{
  "user_id": "sv_9f2a4b8c",
  "topic_id": "sql_join",
  "course_id": "dbms",
  "bkt": {
    "p_know": 0.34, "mastery_level": "weak",
    "p_init": 0.2, "p_transit": 0.25, "p_slip": 0.08, "p_guess": 0.25,
    "num_observations": 3, "correct_observations": 1,
    "incorrect_observations": 2, "skipped_observations": 0
  },
  "fsrs": {
    "state": "learning", "difficulty": 7.0, "stability": 0.1,
    "retrievability": 0.0, "reps": 0, "lapses": 0,
    "scheduled_days": 0, "elapsed_days": 0,
    "last_review_at": null, "due_at": "2026-07-01T10:00:00Z"
  },
  "is_review_optional": false
}
```

> ✅ Khác biệt lớn so với thiết kế cũ: **không còn in-memory registry**. State bền vững
> trong MongoDB, không mất khi restart ai-service.

---

## 3. BKT — cập nhật mức nắm vững (`modules/bkt`)

### 3.1. Đầu vào: một `exam_attempt`

`BKTAttemptProcessor.process_attempt(exam_attempt_id)` (trong `tracker.py`):

1. Đọc document `exam_attempts` theo `_id`. **Chỉ xử lý** status `submitted` hoặc
   `timed_out` (in_progress → raise lỗi).
2. Gom `answers` thành observation theo topic — một câu gắn nhiều `topic_ids` thì mỗi
   topic nhận **một observation riêng**.
3. Câu **bỏ trống** (`selected_option_ids` rỗng) tính như **sai**, nhưng đếm riêng ở
   `skipped_observations`.
4. Với mỗi topic: nạp state cũ từ `user_topic_states`, cập nhật `p_know` theo batch
   của attempt hiện tại, upsert lại.

### 3.2. Công thức (`model.py::update_p_know_batch`)

```
Likelihood theo toàn bộ batch của topic trong một attempt:
  P(batch|know)    = tích các P(observation_i|know)
  P(batch|unknown) = tích các P(observation_i|unknown)

Bayes sau batch:
  posterior = p·P(batch|know) / [p·P(batch|know) + (1 − p)·P(batch|unknown)]

Học thêm (transition) chỉ áp dụng một lần sau batch:
  p_know_mới = posterior + (1 − posterior)·p_transit
```

Guardrail sau batch:

- accuracy `< 20%`: không cho `p_know` tăng.
- accuracy `< 40%`: không cho nhảy sang `mastery_level` cao hơn.
- mỗi attempt chỉ được tăng tối đa **1** `mastery_level` (ví dụ `weak` → tối đa
  `average`, không được vọt thẳng `excellent`).
- nếu topic đã tăng `mastery_level` trong ngày hiện tại, các lần submit lại cùng
  ngày **không được tăng level tiếp**; kết quả xấu vẫn có thể làm giảm level.

**Tham số** lấy theo thứ tự ưu tiên (`_resolve_params`): state cũ trong Mongo →
`topics.bkt_default_params` → mặc định (`p_init=0.2, p_transit=0.25, p_slip=0.08,
p_guess=0.25`).

### 3.3. Phân loại mức nắm vững (`model.py::mastery_level_for`)

| `p_know` | `mastery_level` | Nhãn VI | `is_review_optional` |
|----------|-----------------|---------|:---:|
| < 0.40 | `weak` | Yếu | ❌ (cần ôn) |
| 0.40 – 0.60 | `average` | Trung bình | ❌ |
| 0.60 – 0.75 | `good` | Tốt | ❌ |
| 0.75 – 0.90 | `very_good` | Tốt | ✅ (optional) |
| ≥ 0.90 | `excellent` | Thành thạo | ✅ |

`is_review_optional_for(level)` = True cho `very_good`/`excellent`.

### 3.4. Đầu ra

Response `BKTAttemptResult`: `{ exam_attempt_id, user_id, course_id, updated_topics[] }`
— mỗi phần tử là một `BKTTopicUpdate` (`previous_p_know`, `p_know`, `mastery_level`,
các counter, `is_review_optional`). Song song, `user_topic_states.bkt` đã được upsert.

---

## 4. FSRS — lập lịch ôn tập (`modules/fsrs`)

### 4.1. `initialize_from_bkt` — cầu nối BKT → FSRS

Đọc mọi topic của (user, course), dựa vào `mastery_level` gọi
`scheduler.init_from_mastery()` để đặt lịch ôn ban đầu (**không phải review thật**):

| `mastery_level` | `state` | `difficulty` | `stability` | `due_at` |
|-----------------|---------|:---:|:---:|----------|
| `weak` | learning | 7.0 | 0.1 | ngay bây giờ |
| `average` | learning | 6.0 | 0.5 | +`FSRS_AVERAGE_INIT_DELAY_HOURS` (mặc định 4h) |
| `good` | review | 5.0 | 1.5 | +1 ngày |
| `very_good` / `excellent` | new | giữ nguyên | giữ nguyên | `null` (không ép lịch) |

### 4.2. `review_topic` — cập nhật sau một lần ôn thật

Nhận `rating` (again/hard/good/easy), chạy `scheduler.review()`:

- **retrievability** `R = (1 + t/(9·S))^(−1)` với `t` = số ngày từ lần ôn trước.
- **difficulty** khởi tạo `5.0 + (3 − rating)·0.8`, cập nhật `+ (3 − rating)·0.35`, kẹp [1,10].
- **stability**:
  - rating = again → `S × (0.45 + 0.25·(1 − R))` (phạt quên).
  - còn lại → `S × (1 + growth·(11−D)/10·(1 + max(0.05, 1−R)))`, growth: hard 0.15, good 0.55, easy 1.0.
- **interval** `= 9·S·(1/request_retention − 1)`, kẹp [1, `FSRS_MAX_INTERVAL_DAYS`=365].
- **schedule**: again → `due_at = +30 phút`, state `relearning`; còn lại → `due_at = +interval ngày`, state `review` (hoặc `learning` nếu card mới + hard).
- `reps += 1`; `lapses += 1` nếu again.

Tham số cấu hình (`core/config.py`): `FSRS_REQUEST_RETENTION=0.9`,
`FSRS_MAX_INTERVAL_DAYS=365`, `FSRS_AVERAGE_INIT_DELAY_HOURS=4`.

### 4.3. `get_study_plan` — lộ trình ôn tập (chỉ đọc)

Gom mọi `user_topic_states` của sinh viên (mọi môn), chia hai nhóm:

- **`scheduled`** — `weak/average/good`: cần ôn, có lịch FSRS. Sort theo `p_mastery`
  **thấp nhất trước** (ưu tiên topic yếu). Kèm `next_review`, `interval_days`,
  `stability`, `difficulty` và thông tin môn (`subject_name/icon/color`).
- **`optional`** — `very_good/excellent`: đã chắc, không ép lịch. Sort theo `p_mastery`
  **cao nhất trước**. `is_stale = (now − last_review_at) > 60 ngày` → gợi ý ôn lại.

> 🔑 Đây là API **chỉ đọc**, gọi bao nhiêu lần cũng không làm sai `stability`/`reps`
> — vì nó không gọi `review()`. Lịch chỉ đổi khi có quan sát mới (nộp bài) hoặc
> review thật.

### 4.4. `get_due_topics` / `get_course_progress`

- `due_topics` — các topic có `due_at ≤ now` (query `user_id`, `course_id?`, `limit`).
- `course_progress` — % topic `very_good`/`excellent` trên tổng topic mỗi môn, cho
  dashboard; sort môn yếu (progress thấp) lên đầu.

---

## 5. Luồng đầy đủ

```
Sinh viên nộp bài (đề thi)
        │  POST /courses/exams/:examId/submit   (backend)
        ▼
[1] backend: chấm điểm + lưu exam_attempts + trả kết quả cho FE ngay
        │
        │  ── fire-and-forget (không chặn response) ──
        ▼
[2] POST /api/v1/bkt/exam-attempts/{id}/process   (ai-service)
        │  đọc answers → update_p_know từng topic → upsert user_topic_states.bkt
        ▼
[3] POST /api/v1/fsrs/initialize-from-bkt {user_id, course_id}
        │  đọc mastery_level → init_from_mastery → upsert user_topic_states.fsrs
        ▼
[4] (bất kỳ lúc nào) FE gọi:
    GET /api/v1/fsrs/study-plan/{student_id}      → scheduled[] + optional[]
    GET /api/v1/fsrs/course-progress/{student_id} → % theo môn
        ▼
[5] Chọn topic yếu → POST /api/v1/content/generate {topic_id} → học liệu RAG
        ▼
[6] Làm bài lần sau → quay lại [1], lộ trình cập nhật theo tiến bộ thật
```

Với **topic quiz trong lộ trình ôn tập**, backend còn suy ra FSRS `rating` từ
accuracy của quiz:

| Accuracy | FSRS rating |
|----------|-------------|
| < 40% | `again` |
| 40% – < 60% | `hard` |
| 60% – < 85% | `good` |
| ≥ 85% | `easy` |

Thứ tự sync của topic quiz: BKT process → `initialize-from-bkt` để đồng bộ state
nền → FSRS review thật bằng rating quiz (`study-session/.../complete` nếu quiz
nằm trong session, hoặc `/fsrs/review` nếu làm quiz ngoài session). Vì review
chạy cuối, `due_at`, `stability`, `difficulty`, `reps` cuối cùng phản ánh kết quả
quiz vừa làm, không bị `initialize-from-bkt` ghi đè.

**Nơi kích hoạt trong code:** [`backend/controllers/course.controller.js`](../backend/controllers/course.controller.js)
hàm `submitExam` — sau khi `await attempt.save()`, gọi `fetch` tới BKT process rồi
FSRS initialize theo kiểu *fire-and-forget* (lỗi AI chỉ `console.error`, không ảnh
hưởng response cho sinh viên).

---

## 6. Các case cụ thể

### Case A — Sinh viên mới, làm bài lần đầu, phần lớn topic yếu
1. Nộp đề CSDL, sai nhiều. `exam_attempts` được lưu (status `submitted`).
2. BKT process: mọi topic → `p_know` thấp → `weak`/`average`.
3. FSRS init: `weak` → `due_at` = ngay; `average` → +4h.
4. `GET /study-plan` → hầu hết topic nằm trong `scheduled`, `optional` gần như rỗng.

### Case B — Một topic cải thiện từ Yếu lên Tốt
1. `sql_join` ban đầu `weak`. Sinh viên làm đúng nhiều ở các đề sau.
2. Mỗi lần nộp → BKT process nâng `p_know` dần vượt 0.75 → `very_good`.
3. `is_review_optional` = true; lần FSRS init kế tiếp không ép lịch (state `new`, `due_at=null`).
4. `GET /study-plan` → `sql_join` rời `scheduled`, sang `optional`, `is_stale=false`.

### Case C — Topic "Thành thạo" bị bỏ quên 3 tháng
1. `transaction` đạt `excellent` vào tháng 3, sau đó không đụng tới.
2. BKT không tự giảm `p_know` theo thời gian → vẫn `excellent`.
3. `last_review_at` vẫn là tháng 3 → gọi `study-plan` vào tháng 6:
   `is_stale = (now − last_review_at) > 60 ngày` = true → đẩy lên đầu `optional`.
4. Frontend dùng `is_stale` để hiển thị nhãn "đã lâu chưa ôn".

### Case D — Gọi `study-plan` nhiều lần không làm sai lịch
1. Sinh viên mở dashboard 5 lần/ngày.
2. `get_study_plan` chỉ **đọc** `user_topic_states`, không gọi `review()` → `reps`,
   `stability`, `due_at` giữ nguyên. Lịch chỉ đổi khi nộp bài mới.

### Case E — FSRS `review` thủ công (flashcard)
1. Nếu FE gọi `POST /api/v1/fsrs/review` với rating thật sau một lượt ôn flashcard.
2. `scheduler.review()` cập nhật đầy đủ forgetting curve và `due_at` theo target retention.

---

## 7. Giới hạn đã biết / việc chưa làm

- **Mini quiz trong bài học chưa feed vào BKT.** Endpoint `/api/v1/bkt/update` cũ đã
  ngừng; hiện BKT chỉ cập nhật qua `exam_attempts`. Muốn khép vòng cho mini quiz cần
  tạo một `exam_attempt` (hoặc thêm endpoint observation mới).
- **`is_stale` là rule ngày đơn giản** (>60 ngày), không phân cấp mức độ quên. Có thể
  sort thêm trong `optional` theo `(now − last_reviewed_at)` thực tế nếu cần.
- **Thuật toán FSRS là bản rút gọn tự cài** (không phải FSRS-4/5 chuẩn với 17–19 tham
  số tối ưu hóa). Đủ dùng cho MVP; có thể thay bằng thư viện `fsrs` chuẩn sau.
- **Lệch tên collection**: model backend khai báo `users_topic_states` nhưng ai-service
  dùng `user_topic_states` — xem [`architecture.md`](architecture.md) §6.
