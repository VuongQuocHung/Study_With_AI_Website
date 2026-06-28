# 🎨 Design System — Hệ thống Học tập Sinh viên (VinUni)

> Tài liệu mô tả chi tiết hệ thống thiết kế (Design System) cho ứng dụng học tập sinh viên, lấy cảm hứng từ S-Link PTIT.

---

## 1. Bảng Màu (Color Palette)

| Token             | Hex Code    | Mô tả                          |
|--------------------|-------------|----------------------------------|
| `primary`          | `#C8102E`   | Đỏ PTIT — màu chủ đạo           |
| `primary-dark`     | `#A00D24`   | Đỏ đậm — hover / active states  |
| `secondary`        | `#1A73E8`   | Xanh dương nhấn                  |
| `background`       | `#F5F6FA`   | Nền chung toàn app               |
| `surface`          | `#FFFFFF`   | Nền card, panel, modal           |
| `text-primary`     | `#1A1A2E`   | Văn bản chính                    |
| `text-secondary`   | `#6B7280`   | Văn bản phụ / mô tả             |
| `success`          | `#22C55E`   | Trạng thái thành công            |
| `warning`          | `#F59E0B`   | Trạng thái cảnh báo              |
| `danger`           | `#DC2626`   | Trạng thái lỗi / nguy hiểm      |
| `info`             | `#3B82F6`   | Trạng thái thông tin             |
| `border`           | `#E5E7EB`   | Viền nhẹ                         |

### Cách sử dụng trong Tailwind CSS v4:
```css
/* Đã được khai báo trong index.css qua @theme */
bg-primary         /* Nền đỏ PTIT */
text-primary-dark  /* Text đỏ đậm */
border-border      /* Viền nhẹ */
```

---

## 2. Typography

### Font Family
- **Primary Font:** `Inter` (Google Fonts)
- **Fallback:** `system-ui, -apple-system, sans-serif`

### Quy tắc sử dụng
| Loại        | Class Tailwind                    | Mô tả                    |
|-------------|-----------------------------------|---------------------------|
| Heading 1   | `text-3xl font-bold tracking-tight` | Tiêu đề trang             |
| Heading 2   | `text-2xl font-bold tracking-tight` | Tiêu đề section           |
| Heading 3   | `text-xl font-semibold`           | Tiêu đề nhỏ               |
| Body        | `text-base font-normal leading-relaxed` | Văn bản chính         |
| Caption     | `text-sm text-text-secondary`     | Văn bản phụ / chú thích   |
| Small       | `text-xs text-text-secondary`     | Nhãn nhỏ, metadata        |

---

## 3. Layout

### Cấu trúc tổng thể
```
┌─────────────────────────────────────────────────┐
│                  Header (64px)                  │
├──────────┬──────────────────────────────────────┤
│          │                                      │
│ Sidebar  │           Main Content               │
│ (240px)  │         (flex-1, scroll)             │
│ (fixed)  │                                      │
│          │                                      │
├──────────┴──────────────────────────────────────┤
│                                    [💬 FAB]      │
└─────────────────────────────────────────────────┘
```

### Sidebar (Cố định bên trái, `w-60`)
- **Chiều rộng:** 240px (`w-60`)
- **Vị trí:** Fixed, full height
- **Nền:** `surface` (#FFFFFF)
- **Border:** border-right `border` (#E5E7EB)

#### Nội dung Sidebar:
1. **Logo + Tên hệ thống** (top) — icon + "Hệ thống Học tập"
2. **Navigation Menu:**
   - 🏠 Trang chủ
   - 🗺️ Bản đồ năng lực
   - 📋 Lộ trình ôn tập
   - 📊 Dashboard học tập
   - 📝 Lịch sử bài thi
   - ⚙️ Cài đặt
3. **User Info** (bottom) — Avatar + Tên SV + Mã SV

#### Active State:
- Background: `bg-primary/10` (đỏ nhạt 10%)
- Text: `text-primary` (#C8102E)
- Border-left hoặc rounded-lg highlight

### Header (Top Bar, `h-16`)
- **Chiều cao:** 64px (`h-16`)
- **Nền:** `surface` (#FFFFFF)
- **Shadow:** `shadow-sm`
- **Border:** `border-b border-border`
- **Trái:** Breadcrumb navigation
- **Phải:** Bell icon + Avatar dropdown

### Chatbot Widget (Fixed, bottom-right)
- **FAB Button:** Tròn 56px, `bg-primary`, `shadow-lg`, `z-[9999]`
- **Panel Chat:** 380×520px, `rounded-2xl`, `shadow-2xl`
- **Xuất hiện ở MỌI trang** (được đặt trong Layout)

---

## 4. Components UI tái sử dụng

### 4.1 `<Badge>`
Hiển thị trạng thái dạng nhãn nhỏ.

| Variant   | Background         | Text Color   |
|-----------|---------------------|--------------|
| `success` | `bg-success/10`    | `text-success` |
| `warning` | `bg-warning/10`    | `text-warning` |
| `danger`  | `bg-danger/10`     | `text-danger`  |
| `info`    | `bg-info/10`       | `text-info`    |

**Props:** `variant`, `children`

### 4.2 `<ProgressBar>`
Thanh tiến trình ngang.

**Props:**
- `value`: `0–100` (phần trăm)
- `color`: Tailwind color class (default: `bg-primary`)
- `size`: `sm | md` (default: `md`)

### 4.3 `<Card>`
Container với padding, shadow, bo góc.

**Props:**
- `children`
- `className` (cho custom style)
- `padding`: `sm | md | lg` (default: `md`)
- `hover`: boolean (thêm hover effect)

### 4.4 `<Button>`
Nút bấm đa năng.

| Variant   | Style                                |
|-----------|--------------------------------------|
| `primary` | `bg-primary text-white hover:bg-primary-dark` |
| `outline` | `border-primary text-primary hover:bg-primary/5` |
| `ghost`   | `text-text-secondary hover:bg-gray-100` |

**Size:**
| Size | Padding            | Font Size   |
|------|--------------------|-------------|
| `sm` | `px-3 py-1.5`     | `text-sm`   |
| `md` | `px-4 py-2`       | `text-base` |
| `lg` | `px-6 py-3`       | `text-lg`   |

### 4.5 `<Tag>`
Nhãn hiển thị thông tin ngắn.

**Props:**
- `label`: string
- `color`: Tailwind color (default: `primary`)

---

## 5. Spacing & Sizing

| Token    | Value  | Sử dụng               |
|----------|--------|------------------------|
| `xs`     | 4px    | Khoảng cách nhỏ nhất   |
| `sm`     | 8px    | Padding nhỏ            |
| `md`     | 16px   | Padding mặc định       |
| `lg`     | 24px   | Gap giữa sections      |
| `xl`     | 32px   | Padding lớn            |
| `2xl`    | 48px   | Section spacing         |

---

## 6. Border Radius

| Token       | Value  | Sử dụng              |
|-------------|--------|-----------------------|
| `rounded`   | 6px    | Button, input         |
| `rounded-lg`| 8px    | Card nhỏ              |
| `rounded-xl`| 12px   | Card lớn              |
| `rounded-2xl`| 16px  | Modal, panel          |
| `rounded-full`| 50%  | Avatar, FAB           |

---

## 7. Shadow

| Token        | Mô tả                  | Sử dụng            |
|--------------|-------------------------|---------------------|
| `shadow-sm`  | Shadow nhẹ              | Header, input       |
| `shadow`     | Shadow vừa              | Card                |
| `shadow-lg`  | Shadow nổi              | FAB button          |
| `shadow-xl`  | Shadow đậm              | Dropdown            |
| `shadow-2xl` | Shadow rất đậm          | Modal, chat panel   |

---

## 8. File Structure

```
frontend/src/
├── components/
│   ├── layout/
│   │   ├── Layout.tsx          # Layout wrapper chính
│   │   ├── Sidebar.tsx         # Sidebar navigation
│   │   ├── Header.tsx          # Top bar
│   │   └── ChatbotWidget.tsx   # Chatbot FAB + panel
│   └── ui/
│       ├── Badge.tsx
│       ├── Button.tsx
│       ├── Card.tsx
│       ├── ProgressBar.tsx
│       ├── Tag.tsx
│       └── index.ts            # Re-export tất cả UI components
├── index.css                   # Tailwind config + custom theme
├── App.tsx                     # Router + Layout
└── main.tsx                    # Entry point
```

---

## 9. Responsive Breakpoints

| Breakpoint | Min Width | Mô tả            |
|------------|-----------|-------------------|
| `sm`       | 640px     | Mobile landscape  |
| `md`       | 768px     | Tablet            |
| `lg`       | 1024px    | Desktop           |
| `xl`       | 1280px    | Large desktop     |
| `2xl`      | 1536px    | Extra large       |

> **Lưu ý:** Sidebar sẽ collapse thành hamburger menu trên màn hình < `lg` (1024px).

---

## 10. Accessibility

- Tất cả interactive elements phải có `focus-visible` ring
- Sử dụng `aria-label` cho icon buttons
- Contrast ratio tối thiểu 4.5:1 cho text
- Keyboard navigation support cho sidebar menu
