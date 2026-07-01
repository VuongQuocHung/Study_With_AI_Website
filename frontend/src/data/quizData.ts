// ============================================================
// Subject metadata — Đánh giá năng lực đầu vào
// ============================================================
// Câu hỏi không còn được mock ở đây: QuizPage lấy câu hỏi thật từ ngân hàng đề
// (ai-service /api/v1/assessment/{subject}) và chấm điểm qua BKT cho cả 5 môn
// (xem FRONTEND_TO_BACKEND_SUBJECT trong data/bktTopics.ts).

// Shape câu hỏi đã chuẩn hóa để QuizPage hiển thị (adapt từ AssessmentQuestion).
export interface Question {
  id: number | string;
  content: string;
  code?: string;
  options: { label: string; text: string }[];
}

export interface Subject {
  id: string;
  name: string;
  description: string;
  icon: string;        // emoji
  color: string;       // tailwind color key
  questionCount: number;
  duration: number;    // phút
  difficulty: 'Cơ bản' | 'Trung bình' | 'Nâng cao';
}

// questionCount/duration: 50 câu/môn (toàn bộ ngân hàng đề), ước tính ~45s/câu.
export const SUBJECTS: Subject[] = [
  {
    id: 'mang-may-tinh',
    name: 'Mạng máy tính',
    description: 'Mô hình OSI/TCP-IP, giao thức mạng, định tuyến, subnetting và bảo mật mạng.',
    icon: '🌐',
    color: 'info',
    questionCount: 50,
    duration: 40,
    difficulty: 'Trung bình',
  },
  {
    id: 'co-so-du-lieu',
    name: 'Cơ sở dữ liệu',
    description: 'SQL, chuẩn hóa, ACID, JOIN, indexing, deadlock và tối ưu truy vấn.',
    icon: '🗄️',
    color: 'success',
    questionCount: 50,
    duration: 40,
    difficulty: 'Trung bình',
  },
  {
    id: 'thuat-toan',
    name: 'Cấu trúc dữ liệu & Giải thuật',
    description: 'Tìm kiếm, sắp xếp, đệ quy, cấu trúc dữ liệu, đồ thị và bảng băm.',
    icon: '🧮',
    color: 'danger',
    questionCount: 50,
    duration: 40,
    difficulty: 'Nâng cao',
  },
  {
    id: 'lap-trinh-oop',
    name: 'Lập trình hướng đối tượng',
    description: 'Đóng gói, kế thừa, đa hình, trừu tượng, SOLID và Design Patterns.',
    icon: '🏗️',
    color: 'warning',
    questionCount: 50,
    duration: 40,
    difficulty: 'Trung bình',
  },
  {
    id: 'he-dieu-hanh',
    name: 'Hệ điều hành',
    description: 'Lập lịch CPU, quản lý bộ nhớ, đồng bộ tiến trình, deadlock và hệ thống file.',
    icon: '💻',
    color: 'secondary',
    questionCount: 50,
    duration: 40,
    difficulty: 'Nâng cao',
  },
];

export function getSubjectById(id: string): Subject | undefined {
  return SUBJECTS.find((s) => s.id === id);
}
