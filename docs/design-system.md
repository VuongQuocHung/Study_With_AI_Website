# 🎨 Design System — VPStudy

> Hệ thống thiết kế cho **frontend** của VPStudy (React 19 + **TailwindCSS v4** +
> Vite). Nguồn sự thật: [`frontend/src/index.css`](../frontend/src/index.css) (tokens
> qua `@theme`) và [`frontend/src/components/ui/index.tsx`](../frontend/src/components/ui/index.tsx)
> (component tái sử dụng). Màu chủ đạo đỏ, có hỗ trợ **dark mode**.

---

## 1. Bảng màu (Color Palette)

Khai báo trong `index.css` bằng `@theme` → Tailwind tự sinh class `bg-*`, `text-*`,
`border-*`. Dùng qua tên token, **không** hardcode hex.

| Token | Hex | Mô tả |
|-------|-----|-------|
| `primary` | `#C8102E` | Đỏ — màu chủ đạo |
| `primary-dark` | `#A00D24` | Đỏ đậm — hover / active |
| `primary-light` | `#FEF2F2` | Đỏ rất nhạt — nền nhấn nhẹ |
| `secondary` | `#1A73E8` | Xanh dương nhấn |
| `secondary-dark` | `#1557B0` | Xanh đậm |
| `background` | `#F5F6FA` | Nền chung toàn app |
| `surface` | `#FFFFFF` | Nền card, panel, modal |
| `text-primary` | `#1A1A2E` | Văn bản chính |
| `text-secondary` | `#6B7280` | Văn bản phụ / mô tả |
| `success` | `#22C55E` | Thành công |
| `warning` | `#F59E0B` | Cảnh báo |
| `danger` | `#DC2626` | Lỗi / nguy hiểm |
| `info` | `#3B82F6` | Thông tin |
| `border` | `#E5E7EB` | Viền nhẹ |

```
bg-primary          /* nền đỏ */      text-text-secondary   /* text phụ */
hover:bg-primary-dark                 border-border          /* viền nhẹ */
bg-success/10 text-success            /* nền mờ 10% + chữ đậm màu */
```

### Dark mode

Bật bằng cách thêm class `.dark` lên `<html>` (toggle trong
[`SettingsPage.tsx`](../frontend/src/pages/SettingsPage.tsx), lưu `localStorage['theme']`).
`.dark` override các token nền/chữ/viền — component dùng token nên **tự đổi màu**, không
cần sửa:

| Token | Light | Dark |
|-------|-------|------|
| `background` | `#F5F6FA` | `#0F0F1A` |
| `surface` | `#FFFFFF` | `#1A1A2E` |
| `text-primary` | `#1A1A2E` | `#E5E7EB` |
| `text-secondary` | `#6B7280` | `#9CA3AF` |
| `border` | `#E5E7EB` | `#2D2D44` |
| `primary-light` | `#FEF2F2` | `#2A1015` |

---

## 2. Typography

- **Font:** `Inter` (Google Fonts, import trong `index.css`), fallback
  `system-ui, -apple-system, sans-serif`. `body` line-height 1.6, bật font smoothing.

| Loại | Class Tailwind |
|------|----------------|
| Heading 1 | `text-3xl font-bold tracking-tight` |
| Heading 2 | `text-2xl font-bold tracking-tight` |
| Heading 3 | `text-xl font-semibold` |
| Body | `text-base font-normal leading-relaxed` |
| Caption | `text-sm text-text-secondary` |
| Small | `text-xs text-text-secondary` |

> Nội dung Markdown do LLM sinh (chat, lý thuyết) render qua
> [`components/ui/Markdown.tsx`](../frontend/src/components/ui/Markdown.tsx) với 2
> variant: `chat` (cỡ nhỏ, cho ChatbotWidget) và `article` (cỡ lớn, cho trang lý thuyết).

---

## 3. Layout

```
┌─────────────────────────────────────────────────┐
│                  Header (h-16)                  │
├──────────┬──────────────────────────────────────┤
│ Sidebar  │           Main Content               │
│ (w-60)   │         (flex-1, scroll)             │
│ (fixed)  │                                      │
├──────────┴──────────────────────────────────────┤
│                                    [💬 FAB]      │
└─────────────────────────────────────────────────┘
```

Bao bọc trong [`components/layout/Layout.tsx`](../frontend/src/components/layout/Layout.tsx).

### Sidebar — 3 trạng thái responsive

| Màn hình | Trạng thái | Class |
|----------|-----------|-------|
| `≥ lg` (1024px) | Đầy đủ, có label | `w-60` |
| `sm–lg` | Thu gọn, chỉ icon | `w-16` |
| `< sm` | Drawer bật/tắt (hamburger) | overlay |

Nền `surface`, `border-r border-border`. Menu điều hướng (khớp
[`Sidebar.tsx`](../frontend/src/components/layout/Sidebar.tsx)):

1. 🏠 Trang chủ — `/`
2. 🗺️ Bài kiểm tra đầu vào — `/competency-map`
3. 📋 Lộ trình ôn tập — `/study-plan`
4. 📊 Dashboard học tập — `/dashboard`
5. 📝 Lịch sử bài thi — `/exam-history`
6. ⚙️ Cài đặt — `/settings`

Dưới cùng: avatar + tên + nút đăng xuất. **Active state**: `bg-primary/10 text-primary`,
bo góc.

### Header (`h-16`)
Nền `surface`, `shadow-sm`, `border-b border-border`. Trái: breadcrumb; phải: chuông
thông báo + avatar (gradient `from-primary to-primary-dark`).

### Chatbot Widget (fixed, bottom-right)
- FAB tròn ~56px, `bg-primary`, `shadow-lg`, `z-[9999]`.
- Panel chat bo `rounded-2xl`, `shadow-2xl`.
- Đặt trong `Layout` → xuất hiện ở **mọi trang**. Gọi `POST /api/v1/content/ask`.

---

## 4. Component UI tái sử dụng

Tất cả nằm trong **một file** [`components/ui/index.tsx`](../frontend/src/components/ui/index.tsx)
(không phải mỗi component một file). Import: `import { Button, Card, Badge } from '../components/ui'`.

### 4.1 `<Badge variant children>`
Nhãn trạng thái tròn (`rounded-full`, `text-xs font-semibold`).
`variant`: `success | warning | danger | info` (dạng `bg-{color}/10 text-{color}`).
> ⚠️ Badge **không** có variant `primary` — muốn nhãn đỏ dùng `<Tag color="primary">`.

### 4.2 `<ProgressBar value color? size? showLabel?>`
Thanh tiến trình ngang. `value` 0–100 (tự kẹp); `color` class Tailwind (mặc định
`bg-primary`); `size` `sm`(h-1.5)|`md`(h-2.5); `showLabel` hiện "Tiến trình … %".

### 4.3 `<Card children padding? hover? className?>`
`rounded-xl border border-border bg-surface shadow-sm`. `padding`: `sm`(p-3)|`md`(p-5)|`lg`(p-7).
`hover=true` → nhấc nhẹ `hover:-translate-y-0.5 hover:shadow-md`.

### 4.4 `<Button variant? size? icon? fullWidth? ...props>`
Kế thừa `ButtonHTMLAttributes` (nhận `onClick`, `disabled`, `type`...).

| `variant` | Style |
|-----------|-------|
| `primary` | `bg-primary text-white hover:bg-primary-dark` + shadow |
| `outline` | `border-2 border-primary text-primary hover:bg-primary/5` |
| `ghost` | `text-text-secondary hover:bg-gray-100` |

| `size` | Padding / font |
|--------|----------------|
| `sm` | `px-3 py-1.5 text-sm` |
| `md` | `px-4 py-2 text-sm` |
| `lg` | `px-6 py-3 text-base` |

Có `focus-visible:ring-2 ring-primary` và `disabled:opacity-50`.

### 4.5 `<Tag label color? >`
Nhãn viền mỏng (`rounded-md border text-xs`). `color`: `primary | secondary | success |
warning | danger | info` (mặc định `primary`).

### 4.6 Loading — `<Skeleton>`, `<SkeletonCard>`, `<SkeletonList rows>`, `<Spinner size>`
- `Skeleton` — placeholder shimmer (`width`, `height`, `rounded`: sm/md/lg/full). Dùng
  utility `.skeleton` (gradient shimmer) trong `index.css`.
- `SkeletonCard` / `SkeletonList` — preset ghép sẵn cho card và danh sách.
- `Spinner` — vòng xoay (`sm`/`md`/`lg`), dùng utility `.spinner`, có `role="status"`.

### 4.7 `<EmptyState icon? title description? action?>`
Trạng thái rỗng: icon (mặc định SVG hộp rỗng) + tiêu đề + mô tả + nút hành động
tùy chọn (`{ label, onClick }`).

---

## 5. Spacing & Sizing

| Token | Value | Dùng |
|-------|-------|------|
| `xs` | 4px | khoảng cách nhỏ nhất |
| `sm` | 8px | padding nhỏ |
| `md` | 16px | padding mặc định |
| `lg` | 24px | gap giữa section |
| `xl` | 32px | padding lớn |
| `2xl` | 48px | section spacing |

## 6. Border Radius

| Class | Value | Dùng |
|-------|-------|------|
| `rounded` | 6px | button nhỏ, input |
| `rounded-lg` | 8px | button, card nhỏ |
| `rounded-xl` | 12px | Card |
| `rounded-2xl` | 16px | modal, chat panel |
| `rounded-full` | 50% | avatar, FAB, badge |

## 7. Shadow

| Class | Dùng |
|-------|------|
| `shadow-sm` | header, input, Card |
| `shadow` / `shadow-md` | Card hover |
| `shadow-lg` | FAB |
| `shadow-xl` | dropdown |
| `shadow-2xl` | modal, chat panel |

## 8. Utilities tùy biến (trong `index.css`)

| Class | Công dụng |
|-------|-----------|
| `.skeleton` | nền gradient shimmer (loading) |
| `.spinner`, `.spinner-sm` | vòng xoay loading |
| `.line-clamp-2` | cắt text còn 2 dòng |
| `.scrollbar-thin` | scrollbar mảnh cho vùng cuộn ngang |
| `*:focus-visible` | ring đỏ 2px (WCAG AA) áp dụng toàn cục |

---

## 9. File structure

```
frontend/src/
├── components/
│   ├── layout/
│   │   ├── Layout.tsx          # wrapper: Sidebar + Header + Outlet + ChatbotWidget
│   │   ├── Sidebar.tsx         # nav (3 trạng thái responsive)
│   │   ├── Header.tsx          # top bar
│   │   └── ChatbotWidget.tsx   # FAB + panel chat (RAG)
│   └── ui/
│       ├── index.tsx           # Badge, ProgressBar, Card, Button, Tag,
│       │                       #   Skeleton(+Card/List), Spinner, EmptyState
│       └── Markdown.tsx        # render Markdown (variant chat | article)
├── index.css                   # @theme tokens + dark mode + utilities
├── App.tsx                     # Router + ProtectedRoute + Layout
└── main.tsx                    # entry point
```

---

## 10. Responsive Breakpoints (Tailwind mặc định)

| Breakpoint | Min width | Ghi chú |
|------------|-----------|---------|
| `sm` | 640px | sidebar chuyển sang dạng icon |
| `md` | 768px | tablet |
| `lg` | 1024px | sidebar đầy đủ (`w-60`) |
| `xl` | 1280px | desktop lớn |
| `2xl` | 1536px | rất lớn |

## 11. Accessibility

- Ring focus đỏ toàn cục qua `*:focus-visible` (outline 2px, offset 2px).
- Icon button có `aria-label`; `Spinner` có `role="status"`; `Skeleton` có `aria-hidden`.
- Contrast tối thiểu 4.5:1 cho text (đỏ `#C8102E` trên nền trắng đạt AA).
- Sidebar hỗ trợ điều hướng bàn phím; drawer mobile có nút đóng `aria-label`.