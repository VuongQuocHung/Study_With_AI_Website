// ============================================================
// Mock Result Data — Kết quả & Skill theo từng môn học
// ============================================================

export interface SkillResult {
  name: string;
  score: number;
  total: number;
  percent: number;
  level: 'Tốt' | 'Trung bình' | 'Yếu';
  difficulty: 'Cơ bản' | 'Trung bình' | 'Nâng cao';
}

export interface SubjectResult {
  subjectId: string;
  subjectName: string;
  icon: string;
  color: string;
  totalScore: number;
  totalMax: number;
  correct: number;
  wrong: number;
  skipped: number;
  totalQuestions: number;
  timeMinutes: number;
  rating: string;
  ratingPercent: number;
  skills: SkillResult[];
  aiComment: string;
  strengths: string[];
  weaknesses: string[];
}

function getLevel(percent: number): 'Tốt' | 'Trung bình' | 'Yếu' {
  if (percent >= 70) return 'Tốt';
  if (percent >= 50) return 'Trung bình';
  return 'Yếu';
}

function getRating(percent: number): string {
  if (percent >= 85) return 'Xuất sắc';
  if (percent >= 70) return 'Tốt';
  if (percent >= 55) return 'Trung bình khá';
  if (percent >= 40) return 'Trung bình';
  return 'Cần cải thiện';
}

// ────────────────────────────────────────────────────────────
// 1. Mạng máy tính
// ────────────────────────────────────────────────────────────
const networkSkills: SkillResult[] = [
  { name: 'Mô hình OSI/TCP-IP', score: 9, total: 10, percent: 90, level: 'Tốt', difficulty: 'Cơ bản' },
  { name: 'Giao thức TCP/UDP', score: 8, total: 10, percent: 80, level: 'Tốt', difficulty: 'Cơ bản' },
  { name: 'Địa chỉ IP & Subnetting', score: 5, total: 10, percent: 50, level: 'Trung bình', difficulty: 'Trung bình' },
  { name: 'Thiết bị mạng (Switch, Router)', score: 7, total: 10, percent: 70, level: 'Tốt', difficulty: 'Cơ bản' },
  { name: 'DNS & DHCP', score: 6, total: 10, percent: 60, level: 'Trung bình', difficulty: 'Trung bình' },
  { name: 'Bảo mật mạng & Firewall', score: 3, total: 10, percent: 30, level: 'Yếu', difficulty: 'Nâng cao' },
  { name: 'VLAN & Routing nâng cao', score: 4, total: 10, percent: 40, level: 'Yếu', difficulty: 'Nâng cao' },
];

// ────────────────────────────────────────────────────────────
// 2. Cơ sở dữ liệu
// ────────────────────────────────────────────────────────────
const databaseSkills: SkillResult[] = [
  { name: 'Câu lệnh SQL cơ bản', score: 9, total: 10, percent: 90, level: 'Tốt', difficulty: 'Cơ bản' },
  { name: 'JOIN & Subquery', score: 7, total: 10, percent: 70, level: 'Tốt', difficulty: 'Trung bình' },
  { name: 'Chuẩn hóa (1NF–3NF)', score: 6, total: 10, percent: 60, level: 'Trung bình', difficulty: 'Trung bình' },
  { name: 'Index & Tối ưu truy vấn', score: 4, total: 10, percent: 40, level: 'Yếu', difficulty: 'Nâng cao' },
  { name: 'ACID & Transaction', score: 5, total: 10, percent: 50, level: 'Trung bình', difficulty: 'Trung bình' },
  { name: 'Deadlock & Concurrency', score: 3, total: 10, percent: 30, level: 'Yếu', difficulty: 'Nâng cao' },
  { name: 'NoSQL & Thiết kế Schema', score: 4, total: 10, percent: 40, level: 'Yếu', difficulty: 'Nâng cao' },
];

// ────────────────────────────────────────────────────────────
// 3. Cấu trúc dữ liệu & Giải thuật
// ────────────────────────────────────────────────────────────
const algorithmSkills: SkillResult[] = [
  { name: 'Mảng 1 chiều', score: 9, total: 10, percent: 90, level: 'Tốt', difficulty: 'Cơ bản' },
  { name: 'Mảng 2 chiều & Ma trận', score: 7, total: 10, percent: 70, level: 'Tốt', difficulty: 'Cơ bản' },
  { name: 'Stack & Queue', score: 8, total: 10, percent: 80, level: 'Tốt', difficulty: 'Cơ bản' },
  { name: 'Linked List', score: 6, total: 10, percent: 60, level: 'Trung bình', difficulty: 'Trung bình' },
  { name: 'Cây nhị phân & BST', score: 5, total: 10, percent: 50, level: 'Trung bình', difficulty: 'Trung bình' },
  { name: 'Sắp xếp (Sort)', score: 7, total: 10, percent: 70, level: 'Tốt', difficulty: 'Trung bình' },
  { name: 'Tìm kiếm (Binary Search)', score: 8, total: 10, percent: 80, level: 'Tốt', difficulty: 'Trung bình' },
  { name: 'Đệ quy & Quay lui', score: 4, total: 10, percent: 40, level: 'Yếu', difficulty: 'Nâng cao' },
  { name: 'Chia để trị (Divide & Conquer)', score: 3, total: 10, percent: 30, level: 'Yếu', difficulty: 'Nâng cao' },
  { name: 'Quy hoạch động (DP)', score: 2, total: 10, percent: 20, level: 'Yếu', difficulty: 'Nâng cao' },
  { name: 'Đồ thị (BFS/DFS)', score: 4, total: 10, percent: 40, level: 'Yếu', difficulty: 'Nâng cao' },
  { name: 'Bảng băm (Hash Table)', score: 6, total: 10, percent: 60, level: 'Trung bình', difficulty: 'Trung bình' },
];

// ────────────────────────────────────────────────────────────
// 4. Lập trình OOP
// ────────────────────────────────────────────────────────────
const oopSkills: SkillResult[] = [
  { name: 'Class & Object', score: 9, total: 10, percent: 90, level: 'Tốt', difficulty: 'Cơ bản' },
  { name: 'Encapsulation (Đóng gói)', score: 8, total: 10, percent: 80, level: 'Tốt', difficulty: 'Cơ bản' },
  { name: 'Inheritance (Kế thừa)', score: 8, total: 10, percent: 80, level: 'Tốt', difficulty: 'Cơ bản' },
  { name: 'Polymorphism (Đa hình)', score: 7, total: 10, percent: 70, level: 'Tốt', difficulty: 'Trung bình' },
  { name: 'Abstraction (Trừu tượng)', score: 6, total: 10, percent: 60, level: 'Trung bình', difficulty: 'Trung bình' },
  { name: 'Interface vs Abstract Class', score: 5, total: 10, percent: 50, level: 'Trung bình', difficulty: 'Trung bình' },
  { name: 'SOLID Principles', score: 4, total: 10, percent: 40, level: 'Yếu', difficulty: 'Nâng cao' },
  { name: 'Design Patterns', score: 3, total: 10, percent: 30, level: 'Yếu', difficulty: 'Nâng cao' },
];

// ────────────────────────────────────────────────────────────
// 5. Hệ điều hành
// ────────────────────────────────────────────────────────────
const osSkills: SkillResult[] = [
  { name: 'Khái niệm Process & Thread', score: 7, total: 10, percent: 70, level: 'Tốt', difficulty: 'Cơ bản' },
  { name: 'Lập lịch CPU (Scheduling)', score: 5, total: 10, percent: 50, level: 'Trung bình', difficulty: 'Trung bình' },
  { name: 'Đồng bộ hóa (Semaphore, Mutex)', score: 4, total: 10, percent: 40, level: 'Yếu', difficulty: 'Trung bình' },
  { name: 'Deadlock', score: 3, total: 10, percent: 30, level: 'Yếu', difficulty: 'Nâng cao' },
  { name: 'Quản lý bộ nhớ', score: 5, total: 10, percent: 50, level: 'Trung bình', difficulty: 'Trung bình' },
  { name: 'Bộ nhớ ảo & Paging', score: 3, total: 10, percent: 30, level: 'Yếu', difficulty: 'Nâng cao' },
  { name: 'Hệ thống file', score: 6, total: 10, percent: 60, level: 'Trung bình', difficulty: 'Trung bình' },
  { name: 'I/O & Disk Scheduling', score: 2, total: 10, percent: 20, level: 'Yếu', difficulty: 'Nâng cao' },
];

// ============================================================
// Helper: tính summary từ skills
// ============================================================
function buildResult(
  subjectId: string,
  subjectName: string,
  icon: string,
  color: string,
  skills: SkillResult[],
  timeMinutes: number,
  aiComment: string,
): SubjectResult {
  const avgPercent = Math.round(skills.reduce((s, sk) => s + sk.percent, 0) / skills.length);
  const totalQ = skills.length * 2; // giả lập 2 câu / skill
  const correct = Math.round((avgPercent / 100) * totalQ);
  const wrong = totalQ - correct - Math.floor(Math.random() * 2);
  const skipped = totalQ - correct - wrong;

  const strengths = skills.filter((s) => s.level === 'Tốt').map((s) => s.name);
  const weaknesses = skills.filter((s) => s.level === 'Yếu').map((s) => s.name);

  return {
    subjectId,
    subjectName,
    icon,
    color,
    totalScore: avgPercent,
    totalMax: 100,
    correct: Math.max(0, correct),
    wrong: Math.max(0, wrong),
    skipped: Math.max(0, skipped),
    totalQuestions: totalQ,
    timeMinutes,
    rating: getRating(avgPercent),
    ratingPercent: avgPercent,
    skills,
    aiComment,
    strengths,
    weaknesses,
  };
}

// ============================================================
// Registry
// ============================================================
const RESULTS_MAP: Record<string, SubjectResult> = {
  'mang-may-tinh': buildResult(
    'mang-may-tinh', 'Mạng máy tính', '🌐', 'info', networkSkills, 12,
    'Bạn nắm vững kiến thức cơ bản về mô hình OSI và giao thức TCP/UDP. Tuy nhiên, các chủ đề nâng cao như Bảo mật mạng và VLAN cần được tập trung ôn tập để cải thiện.',
  ),
  'co-so-du-lieu': buildResult(
    'co-so-du-lieu', 'Cơ sở dữ liệu', '🗄️', 'success', databaseSkills, 14,
    'SQL cơ bản và JOIN là thế mạnh của bạn. Cần đầu tư thêm cho các chủ đề Index/Tối ưu truy vấn, Deadlock và NoSQL để có nền tảng vững chắc hơn.',
  ),
  'thuat-toan': buildResult(
    'thuat-toan', 'Cấu trúc dữ liệu & Giải thuật', '🧮', 'danger', algorithmSkills, 15,
    'Bạn có nền tảng tốt về cấu trúc dữ liệu cơ bản (Mảng, Stack, Queue). Tuy nhiên, các kỹ thuật nâng cao như Quy hoạch động, Chia để trị và Đồ thị cần được luyện tập nhiều hơn.',
  ),
  'lap-trinh-oop': buildResult(
    'lap-trinh-oop', 'Lập trình hướng đối tượng', '🏗️', 'warning', oopSkills, 11,
    'Bạn hiểu rõ các nguyên lý OOP cơ bản (Class, Encapsulation, Inheritance). Cần tập trung vào SOLID Principles và Design Patterns để nâng cao kỹ năng thiết kế phần mềm.',
  ),
  'he-dieu-hanh': buildResult(
    'he-dieu-hanh', 'Hệ điều hành', '💻', 'secondary', osSkills, 13,
    'Kiến thức về Process/Thread ở mức tốt. Các chủ đề Deadlock, Bộ nhớ ảo và I/O Scheduling là điểm yếu cần ưu tiên ôn tập trong lộ trình học.',
  ),
};

export function getResultBySubjectId(id: string): SubjectResult | undefined {
  return RESULTS_MAP[id];
}

export { getLevel, getRating };
