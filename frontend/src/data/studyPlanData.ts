// ============================================================
// Mock Data — Lộ trình Ôn tập Đề xuất (AI-generated)
// ============================================================

export type TopicLevel = 'Yếu' | 'Trung bình' | 'Tốt';
export type TopicStatus = 'locked' | 'available' | 'in-progress' | 'completed';

export interface StudyTopic {
  id: string;
  order: number;
  name: string;
  icon: string;
  level: TopicLevel;
  score: number;        // điểm đạt được (vd: 4/10)
  maxScore: number;
  description: string;  // mô tả ngắn
  subtopics: string[];  // chips nội dung con
  estimatedDays: number;
  flashcardCount: number;
  miniQuizCount: number;
  progress: number;     // 0-100
  status: TopicStatus;
}

export interface StudyPlan {
  assessmentDate: string;
  topicCount: number;
  estimatedTotalDays: number;
  topics: StudyTopic[];
}

// ────────────────────────────────────────────────────────────
// 6 chủ đề theo thứ tự ưu tiên (yếu nhất → tốt nhất)
// ────────────────────────────────────────────────────────────
export const studyPlanData: StudyPlan = {
  assessmentDate: '09/06/2026',
  topicCount: 6,
  estimatedTotalDays: 14,
  topics: [
    {
      id: 'co-so-du-lieu',
      order: 1,
      name: 'Cơ sở dữ liệu',
      icon: '🗄️',
      level: 'Yếu',
      score: 2,
      maxScore: 10,
      description: 'Bạn đạt 2/10 ở chủ đề này. Cần ôn tập kỹ phần truy vấn SQL, chuẩn hóa dữ liệu và quản lý giao dịch.',
      subtopics: ['SQL cơ bản', 'JOIN', 'Index', 'Transaction', 'Chuẩn hóa 3NF'],
      estimatedDays: 3,
      flashcardCount: 15,
      miniQuizCount: 2,
      progress: 35,
      status: 'in-progress',
    },
    {
      id: 'mang-may-tinh',
      order: 2,
      name: 'Mạng máy tính',
      icon: '🌐',
      level: 'Yếu',
      score: 3,
      maxScore: 10,
      description: 'Bạn đạt 3/10 ở chủ đề này. Cần củng cố kiến thức về mô hình OSI, giao thức TCP/IP và subnetting.',
      subtopics: ['Mô hình OSI', 'TCP/IP', 'Subnetting', 'DNS', 'Routing'],
      estimatedDays: 3,
      flashcardCount: 12,
      miniQuizCount: 1,
      progress: 0,
      status: 'available',
    },
    {
      id: 'thuat-toan',
      order: 3,
      name: 'Thuật toán',
      icon: '🧮',
      level: 'Trung bình',
      score: 5,
      maxScore: 10,
      description: 'Bạn đạt 5/10 ở chủ đề này. Nên tập trung vào phân tích độ phức tạp, đệ quy và thuật toán đồ thị.',
      subtopics: ['Sắp xếp', 'Tìm kiếm', 'Đệ quy', 'Đồ thị', 'Quy hoạch động'],
      estimatedDays: 3,
      flashcardCount: 18,
      miniQuizCount: 2,
      progress: 0,
      status: 'locked',
    },
    {
      id: 'he-dieu-hanh',
      order: 4,
      name: 'Hệ điều hành',
      icon: '💻',
      level: 'Trung bình',
      score: 6,
      maxScore: 10,
      description: 'Bạn đạt 6/10 ở chủ đề này. Cần ôn lại phần lập lịch CPU, quản lý bộ nhớ và đồng bộ tiến trình.',
      subtopics: ['Lập lịch CPU', 'Quản lý bộ nhớ', 'Deadlock', 'Semaphore', 'Paging'],
      estimatedDays: 2,
      flashcardCount: 10,
      miniQuizCount: 1,
      progress: 0,
      status: 'locked',
    },
    {
      id: 'lap-trinh-oop',
      order: 5,
      name: 'Lập trình OOP',
      icon: '🏗️',
      level: 'Trung bình',
      score: 6,
      maxScore: 10,
      description: 'Bạn đạt 6/10 ở chủ đề này. Cần nắm vững hơn về đa hình, SOLID principles và Design Patterns.',
      subtopics: ['Kế thừa', 'Đa hình', 'Đóng gói', 'SOLID', 'Design Patterns'],
      estimatedDays: 2,
      flashcardCount: 14,
      miniQuizCount: 1,
      progress: 0,
      status: 'locked',
    },
    {
      id: 'cau-truc-du-lieu',
      order: 6,
      name: 'Cấu trúc dữ liệu',
      icon: '📚',
      level: 'Tốt',
      score: 8,
      maxScore: 10,
      description: 'Bạn đạt 8/10 ở chủ đề này. Kết quả tốt! Chỉ cần ôn lại nhanh phần cây nâng cao và bảng băm.',
      subtopics: ['Array & List', 'Stack & Queue', 'Cây nhị phân', 'Heap', 'Hash Table'],
      estimatedDays: 1,
      flashcardCount: 8,
      miniQuizCount: 1,
      progress: 100,
      status: 'completed',
    },
  ],
};
