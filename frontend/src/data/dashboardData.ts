// ============================================================
// Mock Data — Dashboard Học tập
// ============================================================

// ── Types ──
export type TaskType = 'theory' | 'flashcard' | 'quiz';
export type TaskStatus = 'pending' | 'completed';

export interface DailyTask {
  id: string;
  type: TaskType;
  title: string;
  subject: string;
  subjectColor: string;
  estimatedMinutes: number;
  status: TaskStatus;
  completedAt?: string; // ISO string
}

export interface TopicProgress {
  id: string;
  name: string;
  icon: string;
  progress: number;       // 0–100
  totalLessons: number;
  completedLessons: number;
}

export interface CalendarEvent {
  date: string;     // 'YYYY-MM-DD'
  type: 'studied' | 'quiz-deadline';
  label?: string;
}

export interface RecentActivity {
  id: string;
  icon: string;
  text: string;
  timestamp: string; // ISO string
}

export interface DashboardStats {
  streak: number;
  studiedToday: number;
  totalTodayTopics: number;
  studyMinutesToday: number;
  overallProgress: number;
}

// ── Mock Data ──

export const dashboardStats: DashboardStats = {
  streak: 7,
  studiedToday: 3,
  totalTodayTopics: 5,
  studyMinutesToday: 45,
  overallProgress: 38,
};

export const dailyTasks: DailyTask[] = [
  {
    id: 'task-1',
    type: 'theory',
    title: 'Ôn tập: SQL JOIN và Subquery',
    subject: 'Cơ sở dữ liệu',
    subjectColor: 'danger',
    estimatedMinutes: 15,
    status: 'pending',
  },
  {
    id: 'task-2',
    type: 'flashcard',
    title: 'Flashcard: Mô hình OSI 7 tầng',
    subject: 'Mạng máy tính',
    subjectColor: 'info',
    estimatedMinutes: 10,
    status: 'pending',
  },
  {
    id: 'task-3',
    type: 'quiz',
    title: 'Mini Quiz: Thuật toán sắp xếp',
    subject: 'Thuật toán',
    subjectColor: 'warning',
    estimatedMinutes: 20,
    status: 'pending',
  },
  {
    id: 'task-4',
    type: 'theory',
    title: 'Ôn tập: Deadlock trong Hệ điều hành',
    subject: 'Hệ điều hành',
    subjectColor: 'secondary',
    estimatedMinutes: 12,
    status: 'pending',
  },
  {
    id: 'task-5',
    type: 'flashcard',
    title: 'Flashcard: ACID properties',
    subject: 'Cơ sở dữ liệu',
    subjectColor: 'danger',
    estimatedMinutes: 8,
    status: 'completed',
    completedAt: '2026-06-09T08:30:00+07:00',
  },
  {
    id: 'task-6',
    type: 'theory',
    title: 'Ôn tập: Chuẩn hóa 3NF',
    subject: 'Cơ sở dữ liệu',
    subjectColor: 'danger',
    estimatedMinutes: 15,
    status: 'completed',
    completedAt: '2026-06-09T09:15:00+07:00',
  },
  {
    id: 'task-7',
    type: 'quiz',
    title: 'Mini Quiz: TCP vs UDP',
    subject: 'Mạng máy tính',
    subjectColor: 'info',
    estimatedMinutes: 10,
    status: 'completed',
    completedAt: '2026-06-09T10:00:00+07:00',
  },
];

export const topicProgressData: TopicProgress[] = [
  { id: 'co-so-du-lieu',     name: 'Cơ sở dữ liệu',     icon: '🗄️', progress: 35, totalLessons: 20, completedLessons: 7  },
  { id: 'mang-may-tinh',     name: 'Mạng máy tính',      icon: '🌐', progress: 22, totalLessons: 18, completedLessons: 4  },
  { id: 'thuat-toan',        name: 'Thuật toán',          icon: '🧮', progress: 48, totalLessons: 22, completedLessons: 11 },
  { id: 'he-dieu-hanh',      name: 'Hệ điều hành',       icon: '💻', progress: 30, totalLessons: 16, completedLessons: 5  },
  { id: 'lap-trinh-oop',     name: 'Lập trình OOP',      icon: '🏗️', progress: 55, totalLessons: 15, completedLessons: 8  },
  { id: 'cau-truc-du-lieu',  name: 'Cấu trúc dữ liệu',  icon: '📚', progress: 78, totalLessons: 14, completedLessons: 11 },
];

// Calendar events for June 2026
export const calendarEvents: CalendarEvent[] = [
  { date: '2026-06-02', type: 'studied' },
  { date: '2026-06-03', type: 'studied' },
  { date: '2026-06-04', type: 'studied' },
  { date: '2026-06-05', type: 'studied' },
  { date: '2026-06-06', type: 'studied' },
  { date: '2026-06-07', type: 'studied' },
  { date: '2026-06-08', type: 'studied' },
  { date: '2026-06-09', type: 'studied' },
  { date: '2026-06-12', type: 'quiz-deadline', label: 'Quiz: Cơ sở dữ liệu' },
  { date: '2026-06-16', type: 'quiz-deadline', label: 'Quiz: Mạng máy tính' },
  { date: '2026-06-20', type: 'quiz-deadline', label: 'Quiz: Thuật toán' },
];

export interface UpcomingEvent {
  id: string;
  title: string;
  date: string;
  type: 'quiz' | 'review' | 'deadline';
  subject: string;
  subjectColor: string;
}

export const upcomingEvents: UpcomingEvent[] = [
  { id: 'evt-1', title: 'Mini Quiz: Cơ sở dữ liệu', date: '2026-06-12T09:00:00+07:00', type: 'quiz', subject: 'CSDL', subjectColor: 'danger' },
  { id: 'evt-2', title: 'Ôn tập: Subnetting nâng cao',  date: '2026-06-14T14:00:00+07:00', type: 'review', subject: 'Mạng', subjectColor: 'info' },
  { id: 'evt-3', title: 'Mini Quiz: Mạng máy tính',     date: '2026-06-16T09:00:00+07:00', type: 'quiz', subject: 'Mạng', subjectColor: 'info' },
];

export const recentActivities: RecentActivity[] = [
  { id: 'act-1', icon: '🃏', text: 'Hoàn thành flashcard ACID properties',       timestamp: '2026-06-09T10:00:00+07:00' },
  { id: 'act-2', icon: '📖', text: 'Ôn tập xong: Chuẩn hóa 3NF',                timestamp: '2026-06-09T09:15:00+07:00' },
  { id: 'act-3', icon: '📝', text: 'Hoàn thành Mini Quiz TCP vs UDP',             timestamp: '2026-06-09T08:30:00+07:00' },
  { id: 'act-4', icon: '🃏', text: 'Hoàn thành flashcard Mạng máy tính',          timestamp: '2026-06-08T16:45:00+07:00' },
  { id: 'act-5', icon: '📖', text: 'Ôn tập xong: Lập lịch CPU Round Robin',      timestamp: '2026-06-08T14:20:00+07:00' },
];
