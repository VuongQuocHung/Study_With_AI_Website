# Pipeline BKT → FSRS: lộ trình ôn tập cá nhân hóa

Tài liệu này mô tả luồng dữ liệu từ lúc sinh viên nộp bài (đánh giá năng lực
hoặc quiz thường), qua BKT, sang FSRS, đến khi frontend hiển thị lộ trình ôn
tập. Đọc kèm code tại:

- `ai-service/src/modules/bkt/` — BKT (mức độ thành thạo từng topic)
- `ai-service/src/modules/fsrs/` — FSRS (lịch ôn tập theo forgetting curve)
- `ai-service/src/modules/fsrs/bkt_bridge.py` — cầu nối giữa hai bên
- `ai-service/src/api/assessment_router.py`, `bkt_router.py`, `fsrs_router.py`

## 1. Vì sao cần bridge, không gọi FSRS trực tiếp từ BKT

- **BKT** trả lời: "sinh viên hiểu topic này đến mức nào?" — P(L) liên tục
  từ 0 đến 1, cập nhật bằng định lý Bayes mỗi khi có câu trả lời mới.
- **FSRS** trả lời: "bao giờ nên ôn lại cái này để không quên?" — dựa trên
  forgetting curve (stability, difficulty, retrievability), cần một
  "rating" 1-4 (Again/Hard/Good/Easy) làm input mỗi lần ôn.

Hai mô hình giải hai bài toán khác nhau. BKT không tự sinh ra "rating" cho
FSRS, và FSRS không hiểu khái niệm "topic yếu/khá". `bkt_bridge.py` là lớp
dịch giữa hai bên, đứng giữa `bkt/tracker.py` và `fsrs/scheduler.py`.

## 2. Quyết định thiết kế: chỉ đưa Yếu/Trung bình vào FSRS

BKT phân loại mỗi topic theo `P(L)` thành 4 mức (`bkt/tracker.py::learning_action_for_mastery`):

| P(L)        | Nhãn        | learning_action     |
|-------------|-------------|----------------------|
| < 0.40      | Yếu         | `review_foundation`  |
| 0.40 – 0.69 | Trung bình  | `reinforce`          |
| 0.70 – 0.94 | Tốt         | `advance`            |
| ≥ 0.95      | Thành thạo  | `challenge`          |

Pipeline xử lý 2 nhóm khác nhau:

- **Yếu + Trung bình** → đẩy qua FSRS, có lịch ôn cụ thể (`next_review`,
  `stability`, `difficulty`). Đây là nơi FSRS phát huy giá trị: chủ động
  nhắc ôn lại đúng lúc trước khi quên hẳn.
- **Tốt + Thành thạo** → **không** tạo/cập nhật FSRS Card. Chỉ liệt kê vào
  danh sách "ôn thêm nếu muốn" (`optional`), không có lịch ép buộc.

Lý do bỏ FSRS cho nhóm Tốt/Thành thạo: rating của FSRS được calib từ cảm
nhận quên/nhớ *thật* của người học sau một lượt ôn, không phải suy ra gián
tiếp từ kết quả quiz. Dùng FSRS cho nội dung đã chắc chỉ tốn thêm độ phức
tạp (stability/difficulty) mà không có tín hiệu thật để tính cho đúng.

## 3. Vấn đề "quên ngầm" và rule staleness

BKT chỉ cập nhật `P(L)` khi có quan sát mới (làm bài). Nếu một topic đạt
"Thành thạo" rồi sinh viên không động tới trong nhiều tháng, BKT vẫn báo
`P(L)` cao như cũ — không mô hình hóa việc người thật sẽ quên dần theo
thời gian khi không ôn lại.

Giải pháp: thêm `SkillState.last_reviewed_at` (cập nhật mỗi lần
`record_response`). Khi liệt kê danh sách "ôn thêm" (`optional`), nếu
`last_reviewed_at` đã quá `DEFAULT_STALE_AFTER_DAYS` (mặc định **60 ngày**),
topic đó được đánh dấu `is_stale=True` và đẩy lên đầu danh sách — dù
`P(L)` vẫn cao. Đây **không phải** FSRS, chỉ là một phép so sánh ngày đơn
giản, rẻ tiền.

## 4. Luồng hoạt động đầy đủ

```
Sinh viên nộp bài (assessment hoặc quiz)
        │
        ▼
[1] tracker.record_response(skill_id, is_correct)  — BKT cập nhật P(L)
        │                                             + last_reviewed_at
        ▼
[2] sync_reviewed_skills(tracker, cards, skill_ids) — bkt_bridge.py
        │
        ├─ skill Yếu/Trung bình  → FSRSScheduler.review(card, rating)
        │                          rating: Yếu=1 (Again), Trung bình=2 (Hard)
        │                          → cập nhật next_review/stability/difficulty
        │
        └─ skill Tốt/Thành thạo  → bỏ qua, không tạo/đụng Card
        │
        ▼
[3] (bất kỳ lúc nào sau đó, ví dụ load dashboard)
    GET /api/v1/fsrs/study-plan/{student_id}  — build_study_plan()
        │
        ├─ scheduled: skill Yếu/Trung bình đang có Card  → đọc next_review
        │   (KHÔNG gọi lại scheduler.review() ở bước này — chỉ đọc)
        │
        └─ optional: skill Tốt/Thành thạo
            → is_stale = (now - last_reviewed_at) >= 60 ngày
```

**Điểm mấu chốt:** `sync_reviewed_skills` (bước [2], có ghi/mutate FSRS
Card) chỉ chạy **đúng một lần** ngay sau khi BKT có quan sát mới thật.
`build_study_plan` (bước [3], chỉ đọc) có thể gọi bao nhiêu lần cũng được
mà không làm sai lệch `stability`/`reps` của FSRS — vì nó không review lại.
Nếu gọi `scheduler.review()` mỗi lần ai đó mở dashboard, FSRS sẽ tưởng có
một lượt ôn mới mỗi lần xem trang, làm sai toàn bộ phép tính forgetting
curve.

## 5. Nơi gọi sync trong code

| Sự kiện sinh quan sát mới                          | File                          | Gọi sync sau khi nào |
|-----------------------------------------------------|-------------------------------|------------------------|
| Nộp bài đánh giá năng lực (`POST /assessment/submit`) | `assessment_router.py`        | Sau loop `record_response` cho mọi topic trong bài |
| Nộp quiz thường (`POST /bkt/update`)                 | `bkt_router.py`                | Sau loop `record_response` cho mọi `responses` trong request |

Cả hai chỉ truyền **đúng các `skill_id` vừa có quan sát trong request đó**
vào `sync_reviewed_skills` — không quét lại toàn bộ tracker, nên không vô
tình "review" các skill cũ không liên quan tới lần nộp bài này.

## 6. API

### `GET /api/v1/fsrs/study-plan/{student_id}?subject=...`

Trả về toàn bộ lộ trình ôn tập hiện tại (chỉ đọc, an toàn để gọi nhiều lần):

```json
{
  "student_id": "sv_01",
  "subject": null,
  "scheduled": [
    {
      "skill_id": "sql_subquery",
      "subject": "Cơ sở dữ liệu",
      "level": "Yếu",
      "p_mastery": 0.1765,
      "next_review": "2026-06-20T16:28:51",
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
      "p_mastery": 0.7079,
      "last_reviewed_at": "2026-06-19T16:28:51",
      "is_stale": false
    }
  ],
  "generated_at": "2026-06-19T16:29:31"
}
```

> **Lưu ý:** tham số `subject` lọc theo **tên đầy đủ** môn học (ví dụ
> `"Cơ sở dữ liệu"`), không phải key ngắn (`csdl`) — theo đúng convention
> sẵn có của `StudentTracker.get_learning_plan(subject=...)`. Bỏ trống để
> lấy toàn bộ môn.

### Các endpoint liên quan (không đổi hành vi, chỉ wire thêm sync)

- `POST /api/v1/assessment/submit` — chấm bài + cập nhật BKT + sync FSRS.
- `POST /api/v1/bkt/update` — cập nhật BKT từ quiz thường + sync FSRS.
- `POST /api/v1/fsrs/review`, `GET /api/v1/fsrs/due-cards` — API FSRS gốc
  cho flashcard thông thường (không qua BKT), nay đã sửa để lưu Card theo
  từng `student_id` riêng (trước đây dùng chung 1 dict toàn cục, hai sinh
  viên có thể bị đụng Card nếu trùng `card_id`).

## 7. Các case cụ thể

### Case A — Sinh viên mới, làm bài lần đầu, toàn bộ topic đều yếu

1. Nộp 50 câu CSDL, sai nhiều hơn đúng ở mọi topic.
2. Mọi topic rơi vào Yếu/Trung bình → `sync_reviewed_skills` tạo Card mới
   (state `NEW`) cho từng topic, rating 1 hoặc 2 → FSRS cho `interval_days`
   rất ngắn (thường 1 ngày).
3. `GET /study-plan` → toàn bộ topic nằm trong `scheduled`, `optional` rỗng.

### Case B — Một topic cải thiện từ Yếu lên Tốt sau vài lần ôn

1. Lần 1: `sql_join` ở Yếu (P(L)=0.2) → có Card, `next_review` ngày mai.
2. Sinh viên ôn đúng nhiều lần `sql_join` qua các quiz sau → P(L) tăng dần
   vượt 0.7 → learning_action đổi thành `advance` (Tốt).
3. Lần `sync_reviewed_skills` kế tiếp gọi với `sql_join` trong danh sách:
   action không còn trong `_ACTION_TO_RATING` → **bỏ qua**, Card cũ của
   `sql_join` giữ nguyên trạng thái cuối cùng, không review thêm.
4. `GET /study-plan` → `sql_join` biến mất khỏi `scheduled` (vì lọc theo
   learning_action hiện tại, không theo "có Card hay không"), xuất hiện
   trong `optional` với `is_stale=false` (vừa ôn).

### Case C — Topic "Thành thạo" bị bỏ quên 3 tháng

1. `transaction` đạt P(L)=0.97 (Thành thạo) vào tháng 3, từ đó sinh viên
   không làm thêm câu nào về `transaction`.
2. BKT không tự giảm P(L) theo thời gian → vẫn báo "Thành thạo" nếu chỉ
   nhìn P(L) đơn thuần.
3. `last_reviewed_at` của `transaction` vẫn là ngày tháng 3 → khi gọi
   `GET /study-plan` vào tháng 6 (cách > 60 ngày), `_optional_items` tính
   `is_stale=True` → `transaction` được đẩy lên đầu danh sách `optional`
   dù `level` vẫn là "Thành thạo".
4. Frontend có thể dùng `is_stale` để hiển thị nhãn nhắc nhẹ ("đã lâu
   không ôn") cho các mục này, phân biệt với mục Tốt/Thành thạo còn mới.

### Case D — Quiz thường (không qua assessment) cũng phải đồng bộ

1. Sinh viên làm một mini-quiz trong bài học (gọi `POST /bkt/update`, không
   qua `/assessment/submit`).
2. `bkt_router.py` cũng gọi `sync_reviewed_skills` với đúng các `skill_id`
   trong request đó — đảm bảo FSRS không "mù" với những quan sát đến từ
   nguồn khác ngoài bài đánh giá năng lực ban đầu.

### Case E — Gọi `study-plan` nhiều lần liên tiếp không làm sai lịch

1. Sinh viên mở dashboard 5 lần trong ngày, mỗi lần gọi `GET /study-plan`.
2. `build_study_plan` chỉ đọc Card hiện có (`card.next_review`,
   `card.stability`...), không gọi `scheduler.review()` → `reps`,
   `stability`, `next_review` của mọi Card giữ nguyên suốt 5 lần gọi đó.
3. Lịch ôn chỉ thay đổi khi có quan sát mới thật (Case A/B), không bị ảnh
   hưởng bởi việc xem dashboard bao nhiêu lần.

## 8. Giới hạn đã biết / việc chưa làm

- `is_stale` chỉ là một rule ngày đơn giản, không cộng dồn nhiều mức độ
  "quên" — một topic stale 61 ngày và stale 400 ngày được xử lý giống
  nhau (đều `is_stale=True`). Nếu cần phân cấp mức độ ưu tiên trong nhóm
  optional, có thể sort thêm theo `(now - last_reviewed_at)` thực tế.
- `sync_reviewed_skills`/`build_study_plan` đang lưu Card/Tracker trong
  RAM (dict toàn cục theo `student_id`), mất khi restart service — giống
  cách BKT tracker hiện tại đang lưu, cần thay bằng DB khi lên production.
- Frontend (`/quiz`, `/dashboard`) chưa gọi `GET /study-plan` — đây là
  bước tiếp theo để hiển thị lộ trình ôn tập thật trên UI.
