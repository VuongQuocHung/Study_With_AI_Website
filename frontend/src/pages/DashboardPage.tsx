import { useState, useMemo, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  format, startOfMonth, endOfMonth, startOfWeek, endOfWeek,
  eachDayOfInterval, isSameMonth, isToday,
} from 'date-fns';
import { vi } from 'date-fns/locale';
import { Card, Badge, Button, Tag } from '../components/ui';
import {
  dashboardStats,
  calendarEvents,
} from '../data/dashboardData';
import type { DailyTask, TaskType } from '../data/dashboardData';
import { fetchCourseProgress, fetchExamHistory } from '../api/assessment';
import type { CourseProgressItem, ExamHistoryItem } from '../api/assessment';
import {
  Flame, BookOpen, Timer, TrendingUp, ChevronRight,
  CheckCircle2, Circle, ChevronDown, ChevronUp,
  ArrowRight, Calendar, Clock, Sparkles, Target, Loader2, Folder,
} from 'lucide-react';

// ============================================================
// Helpers
// ============================================================
function getGreeting(): string {
  const h = new Date().getHours();
  if (h < 12) return 'Chào buổi sáng';
  if (h < 18) return 'Chào buổi chiều';
  return 'Chào buổi tối';
}

const taskTypeConfig: Record<TaskType, { icon: string; label: string }> = {
  theory:    { icon: '📖', label: 'Ôn lý thuyết' },
  flashcard: { icon: '🃏', label: 'Flashcard' },
  quiz:      { icon: '📝', label: 'Mini Quiz' },
};

function getProgressColor(pct: number): string {
  if (pct >= 70) return '#22C55E';   // success
  if (pct >= 40) return '#F59E0B';   // warning
  return '#DC2626';                  // danger
}

function getProgressTrack(pct: number): string {
  if (pct >= 70) return 'rgba(34,197,94,0.12)';
  if (pct >= 40) return 'rgba(245,158,11,0.12)';
  return 'rgba(220,38,38,0.12)';
}

function timeAgo(isoStr: string): string {
  const diff = Date.now() - new Date(isoStr).getTime();
  const minutes = Math.floor(diff / 60000);
  if (minutes < 1) return 'Vừa xong';
  if (minutes < 60) return `${minutes} phút trước`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours} giờ trước`;
  const days = Math.floor(hours / 24);
  return `${days} ngày trước`;
}

// ============================================================
// Donut Progress Component
// ============================================================
interface DonutProps {
  value: number;
  size?: number;
  strokeWidth?: number;
}

function DonutProgress({ value, size = 64, strokeWidth = 5 }: DonutProps) {
  const radius = (size - strokeWidth) / 2;
  const circumference = 2 * Math.PI * radius;
  const offset = circumference - (value / 100) * circumference;
  const color = getProgressColor(value);
  const track = getProgressTrack(value);

  return (
    <div className="relative" style={{ width: size, height: size }}>
      <svg width={size} height={size} className="-rotate-90">
        <circle
          cx={size / 2} cy={size / 2} r={radius}
          fill="none" stroke={track} strokeWidth={strokeWidth}
        />
        <circle
          cx={size / 2} cy={size / 2} r={radius}
          fill="none" stroke={color} strokeWidth={strokeWidth}
          strokeLinecap="round"
          strokeDasharray={circumference}
          strokeDashoffset={offset}
          className="transition-all duration-700 ease-out"
        />
      </svg>
      <span
        className="absolute inset-0 flex items-center justify-center text-xs font-bold"
        style={{ color }}
      >
        {value}%
      </span>
    </div>
  );
}

// ============================================================
// Mini Calendar Component
// ============================================================
function MiniCalendar() {
  const today = new Date();
  const monthStart = startOfMonth(today);
  const monthEnd = endOfMonth(today);
  const calStart = startOfWeek(monthStart, { weekStartsOn: 1 });
  const calEnd = endOfWeek(monthEnd, { weekStartsOn: 1 });
  const days = eachDayOfInterval({ start: calStart, end: calEnd });

  const weekDays = ['T2', 'T3', 'T4', 'T5', 'T6', 'T7', 'CN'];

  // Build lookup: date string → event types
  const eventMap = useMemo(() => {
    const map = new Map<string, Set<string>>();
    calendarEvents.forEach((evt) => {
      const key = evt.date;
      if (!map.has(key)) map.set(key, new Set());
      map.get(key)!.add(evt.type);
    });
    return map;
  }, []);

  return (
    <div>
      {/* Month header */}
      <div className="mb-3 flex items-center justify-between">
        <h3 className="text-sm font-bold text-text-primary">
          {format(today, 'MMMM yyyy', { locale: vi })}
        </h3>
        <Calendar className="h-4 w-4 text-text-secondary" />
      </div>

      {/* Weekday headers */}
      <div className="grid grid-cols-7 gap-0.5 mb-1">
        {weekDays.map((d) => (
          <div key={d} className="text-center text-[10px] font-semibold text-text-secondary uppercase">
            {d}
          </div>
        ))}
      </div>

      {/* Day grid */}
      <div className="grid grid-cols-7 gap-0.5">
        {days.map((day) => {
          const dateStr = format(day, 'yyyy-MM-dd');
          const inMonth = isSameMonth(day, today);
          const isCurrentDay = isToday(day);
          const events = eventMap.get(dateStr);
          const hasStudied = events?.has('studied');
          const hasQuiz = events?.has('quiz-deadline');

          return (
            <div
              key={dateStr}
              className={`relative flex flex-col items-center justify-center rounded-lg py-1.5 text-xs transition-colors ${
                isCurrentDay
                  ? 'bg-primary/10 font-bold text-primary ring-2 ring-primary/50'
                  : inMonth
                  ? 'text-text-primary hover:bg-gray-50'
                  : 'text-gray-300'
              }`}
            >
              <span className={isCurrentDay ? 'font-bold' : ''}>{format(day, 'd')}</span>
              {/* Event dots */}
              {inMonth && (hasStudied || hasQuiz) && (
                <div className="flex gap-0.5 mt-0.5">
                  {hasStudied && (
                    <span className="h-1 w-1 rounded-full bg-success" />
                  )}
                  {hasQuiz && (
                    <span className="h-1 w-1 rounded-full bg-danger" />
                  )}
                </div>
              )}
            </div>
          );
        })}
      </div>

      {/* Legend */}
      <div className="mt-2 flex items-center gap-3 text-[10px] text-text-secondary">
        <span className="flex items-center gap-1">
          <span className="h-1.5 w-1.5 rounded-full bg-success" /> Đã học
        </span>
        <span className="flex items-center gap-1">
          <span className="h-1.5 w-1.5 rounded-full bg-danger" /> Deadline quiz
        </span>
      </div>
    </div>
  );
}

// ============================================================
// Task Item Component
// ============================================================
interface TaskItemProps {
  task: DailyTask;
  onToggle: (id: string) => void;
  onStart?: (id: string) => void;
}

function TaskItem({ task, onToggle, onStart }: TaskItemProps) {
  const typeInfo = taskTypeConfig[task.type];
  const isCompleted = task.status === 'completed';

  return (
    <div
      className={`group flex items-center gap-3 rounded-2xl border p-3.5 transition-all duration-300 ${
        isCompleted
          ? 'border-border/50 bg-gray-50/50 opacity-70'
          : 'border-border bg-white hover:shadow-soft hover:border-primary/20 hover:-translate-y-0.5'
      }`}
    >
      {/* Checkbox */}
      <button
        onClick={() => onToggle(task.id)}
        className="flex-shrink-0 transition-transform duration-150 hover:scale-110"
        aria-label={isCompleted ? 'Đánh dấu chưa hoàn thành' : 'Đánh dấu hoàn thành'}
      >
        {isCompleted ? (
          <CheckCircle2 className="h-5 w-5 text-success" />
        ) : (
          <Circle className="h-5 w-5 text-gray-300 group-hover:text-primary/50" />
        )}
      </button>

      {/* Task icon */}
      <span className="text-lg flex-shrink-0">{typeInfo.icon}</span>

      {/* Content */}
      <div className="min-w-0 flex-1">
        <p className={`text-sm font-medium leading-tight ${
          isCompleted ? 'line-through text-text-secondary' : 'text-text-primary'
        }`}>
          {task.title}
        </p>
        <div className="mt-1 flex flex-wrap items-center gap-1.5">
          <Tag label={task.subject} color={task.subjectColor} />
          <span className="flex items-center gap-0.5 text-[11px] text-text-secondary">
            <Clock className="h-3 w-3" />
            ~{task.estimatedMinutes} phút
          </span>
        </div>
      </div>

      {/* Action */}
      {!isCompleted && (
        <Button 
          variant="ghost" 
          size="sm" 
          className="!px-2 !py-1 opacity-0 group-hover:opacity-100 transition-opacity z-10"
          onClick={() => onStart?.(task.id)}
        >
          Làm ngay <ArrowRight className="h-3.5 w-3.5" />
        </Button>
      )}
      {isCompleted && task.completedAt && (
        <span className="text-[11px] text-text-secondary flex-shrink-0">
          {timeAgo(task.completedAt)}
        </span>
      )}
    </div>
  );
}

// ============================================================
// Main Dashboard Page
// ============================================================
export default function DashboardPage() {
  const navigate = useNavigate();
  const [tasks, setTasks] = useState<DailyTask[]>([]);
  
  // Parse user info from localStorage to get the name
  const userStr = localStorage.getItem('user');
  const user = userStr ? JSON.parse(userStr) : null;
  const fullName = user?.full_name || 'Học viên';

  const [showCompleted, setShowCompleted] = useState(true);
  const [studyPlanLoading, setStudyPlanLoading] = useState(true);

  // State cho tiến độ môn học (lấy từ API thay vì mock)
  const [courseProgress, setCourseProgress] = useState<CourseProgressItem[]>([]);
  const [progressLoading, setProgressLoading] = useState(true);
  const [expandedProgressCourseId, setExpandedProgressCourseId] = useState<string | null>(null);

  // State cho lịch sử bài thi gần nhất (thay thế mock "Hoạt động gần đây")
  const [recentExams, setRecentExams] = useState<ExamHistoryItem[]>([]);
  const [examsLoading, setExamsLoading] = useState(true);

  // State cho accordion của các môn học trong "Tuần này cần làm"
  const [expandedCourses, setExpandedCourses] = useState<Record<string, boolean>>({});

  const toggleCourse = (subject: string) => {
    setExpandedCourses(prev => ({ ...prev, [subject]: !prev[subject] }));
  };

  useEffect(() => {
    let cancelled = false;
    let retryTimer: ReturnType<typeof setTimeout> | undefined;

    // A single backend call now supplies both course progress and review tasks from enrollments.
    const loadEnrollments = async (retry = 0) => {
      try {
        const res = await fetchCourseProgress();
        if (cancelled) return;
        setCourseProgress(res.courses);

        const levelLabel: Record<string, string> = {
          weak: 'Yếu',
          average: 'Trung bình',
          good: 'Tốt',
          very_good: 'Rất tốt',
          excellent: 'Thành thạo'
        };
        const mappedTasks: DailyTask[] = res.courses.flatMap((course) =>
          course.review_tasks.map((item) => {
            const level = levelLabel[item.mastery_level] || 'Yếu';
            return {
              id: item.topic_id,
              type: 'quiz',
              title: `Ôn tập: ${item.topic_name || item.topic_id} (${level})`,
              subject: course.name,
              subjectColor: level === 'Yếu' ? 'danger' : level === 'Trung bình' ? 'warning' : 'success',
              estimatedMinutes: 15,
              status: 'pending'
            };
          })
        );
        setTasks(mappedTasks);

        const isPending = res.courses.some(course => course.progress_status === 'pending');
        if (isPending && retry < 5) {
          retryTimer = setTimeout(() => loadEnrollments(retry + 1), 1500);
        } else {
          setProgressLoading(false);
          setStudyPlanLoading(false);
        }
      } catch (err) {
        console.error('Lỗi khi lấy tiến độ môn học:', err);
        if (!cancelled) {
          setProgressLoading(false);
          setStudyPlanLoading(false);
        }
      }
    };

    loadEnrollments();

    // Gọi API lấy 6 bài thi gần nhất
    fetchExamHistory()
      .then((history) => {
        if (!cancelled) setRecentExams(history.slice(0, 6));
      })
      .catch((err) => console.error('Lỗi khi lấy lịch sử bài thi:', err))
      .finally(() => { if (!cancelled) setExamsLoading(false); });

    return () => {
      cancelled = true;
      if (retryTimer) clearTimeout(retryTimer);
    };
  }, []);

  const pendingTasks = useMemo(() => tasks.filter((t) => t.status === 'pending'), [tasks]);
  const completedTasks = useMemo(() => tasks.filter((t) => t.status === 'completed'), [tasks]);
  const overallProgress = useMemo(() => {
    const totalTopics = courseProgress.reduce((sum, course) => sum + course.total_count, 0);
    const masteredTopics = courseProgress.reduce((sum, course) => sum + course.mastered_count, 0);
    return totalTopics ? Math.round((masteredTopics / totalTopics) * 100) : 0;
  }, [courseProgress]);

  const groupedPendingTasks = useMemo(() => {
    const groups: Record<string, DailyTask[]> = {};
    pendingTasks.forEach(t => {
      if (!groups[t.subject]) groups[t.subject] = [];
      groups[t.subject].push(t);
    });
    return groups;
  }, [pendingTasks]);

  const groupedCompletedTasks = useMemo(() => {
    const groups: Record<string, DailyTask[]> = {};
    completedTasks.forEach(t => {
      if (!groups[t.subject]) groups[t.subject] = [];
      groups[t.subject].push(t);
    });
    return groups;
  }, [completedTasks]);

  function toggleTask(id: string) {
    setTasks((prev) =>
      prev.map((t) =>
        t.id === id
          ? {
              ...t,
              status: t.status === 'completed' ? 'pending' : 'completed',
              completedAt: t.status === 'pending' ? new Date().toISOString() : undefined,
            }
          : t
      )
    );
  }

  return (
    <div className="space-y-6 pb-8">
      {/* ═══════════════════════════════════════════════════
          ROW 1 — Welcome + Stats
         ═══════════════════════════════════════════════════ */}
      <div className="animate-fade-in-up">
        <h1 className="text-3xl font-extrabold tracking-tight text-transparent bg-clip-text bg-gradient-to-r from-primary to-primary-dark pb-1">
          {getGreeting()}, {fullName} 👋
        </h1>
        <p className="mt-1 text-sm text-text-secondary leading-relaxed">
          Hãy tiếp tục lộ trình học tập. Bạn đang có chuỗi {dashboardStats.streak} ngày liên tiếp!
        </p>
      </div>

      {/* Stat Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {/* Streak */}
        <Card hover className="relative overflow-hidden">
          <div className="absolute -right-4 -top-4 h-20 w-20 rounded-full bg-orange-500/5 blur-xl" />
          <div className="relative flex items-center gap-4">
            <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-orange-500/10">
              <Flame className="h-6 w-6 text-orange-500" />
            </div>
            <div>
              <p className="text-2xl font-extrabold text-text-primary">{dashboardStats.streak}</p>
              <p className="text-xs text-text-secondary font-medium">🔥 Streak hiện tại (ngày)</p>
            </div>
          </div>
        </Card>

        {/* Studied today */}
        <Card hover className="relative overflow-hidden">
          <div className="absolute -right-4 -top-4 h-20 w-20 rounded-full bg-secondary/5 blur-xl" />
          <div className="relative flex items-center gap-4">
            <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-secondary/10">
              <BookOpen className="h-6 w-6 text-secondary" />
            </div>
            <div>
              <p className="text-2xl font-extrabold text-text-primary">
                {dashboardStats.studiedToday}/{dashboardStats.totalTodayTopics}
              </p>
              <p className="text-xs text-text-secondary font-medium">📚 Đã học hôm nay</p>
            </div>
          </div>
        </Card>

        {/* Time */}
        <Card hover className="relative overflow-hidden">
          <div className="absolute -right-4 -top-4 h-20 w-20 rounded-full bg-primary/5 blur-xl" />
          <div className="relative flex items-center gap-4">
            <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-primary/10">
              <Timer className="h-6 w-6 text-primary" />
            </div>
            <div>
              <p className="text-2xl font-extrabold text-text-primary">{dashboardStats.studyMinutesToday}</p>
              <p className="text-xs text-text-secondary font-medium">⏱️ Phút học hôm nay</p>
            </div>
          </div>
        </Card>

        {/* Overall Progress */}
        <Card hover className="relative overflow-hidden">
          <div className="absolute -right-4 -top-4 h-20 w-20 rounded-full bg-success/5 blur-xl" />
          <div className="relative flex items-center gap-4">
            <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-success/10">
              <TrendingUp className="h-6 w-6 text-success" />
            </div>
            <div>
              <p className="text-2xl font-extrabold text-text-primary">{overallProgress}%</p>
              <p className="text-xs text-text-secondary font-medium">📈 Tiến độ tổng</p>
            </div>
          </div>
        </Card>
      </div>

      {/* ═══════════════════════════════════════════════════
          ROW 2 — Weekly Tasks
         ═══════════════════════════════════════════════════ */}
      <Card padding="lg">
        <div className="mb-4 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <h2 className="text-lg font-bold tracking-tight text-text-primary">
              📋 Tuần này cần làm
            </h2>
            <Badge variant="danger">{pendingTasks.length} còn lại</Badge>
          </div>
          <span className="text-xs text-text-secondary">
            {completedTasks.length}/{tasks.length} hoàn thành
          </span>
        </div>

        {studyPlanLoading ? (
          <div className="flex items-center justify-center gap-2 py-8 text-sm text-text-secondary">
            <Loader2 className="h-4 w-4 animate-spin" /> Đang tải danh sách bài tập...
          </div>
        ) : tasks.length === 0 ? (
          <div className="flex flex-col items-center justify-center py-8 text-center">
            <Sparkles className="h-10 w-10 text-text-secondary/50 mb-3" />
            <p className="text-sm font-semibold text-text-primary mb-1">Tuần này thảnh thơi!</p>
            <p className="text-xs text-text-secondary">Hiện tại không có chủ đề nào cần ôn tập gấp.</p>
          </div>
        ) : (
          <>
            {/* Pending tasks */}
            <div className="space-y-4 max-h-[500px] overflow-y-auto pr-2 scrollbar-thin">
              {Object.entries(groupedPendingTasks).map(([subject, subjectTasks]) => {
                const isExpanded = !!expandedCourses[subject];
                return (
                  <div key={subject} className="space-y-2">
                    <button 
                      onClick={() => toggleCourse(subject)}
                      className="w-full text-left text-sm font-semibold text-text-primary flex items-center justify-between border-b border-border pb-1 mb-2 hover:text-primary transition-colors"
                    >
                      <span className="flex items-center gap-1.5">
                        <Folder className="h-4 w-4 text-primary" />
                        {subject}
                      </span>
                      {isExpanded ? <ChevronUp className="h-4 w-4 text-text-secondary" /> : <ChevronDown className="h-4 w-4 text-text-secondary" />}
                    </button>
                    {isExpanded && (
                      <div className="space-y-2 animate-in fade-in slide-in-from-top-1 duration-200">
                        {subjectTasks.map((task) => (
                          <TaskItem key={task.id} task={task} onToggle={toggleTask} onStart={() => navigate(`/lesson/${task.id}`)} />
                        ))}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>

            {/* Completed section (collapsible) */}
            {completedTasks.length > 0 && (
              <div className="mt-4">
                <button
                  onClick={() => setShowCompleted(!showCompleted)}
                  className="flex items-center gap-1.5 text-sm font-medium text-text-secondary hover:text-text-primary transition-colors mb-2"
                >
                  {showCompleted ? (
                    <ChevronUp className="h-4 w-4" />
                  ) : (
                    <ChevronDown className="h-4 w-4" />
                  )}
                  Đã hoàn thành ({completedTasks.length})
                </button>

                {showCompleted && (
                  <div className="space-y-4 animate-in fade-in slide-in-from-top-1 duration-200 mt-3 max-h-[300px] overflow-y-auto pr-2 scrollbar-thin">
                    {Object.entries(groupedCompletedTasks).map(([subject, subjectTasks]) => {
                      const key = `completed-${subject}`;
                      const isExpanded = !!expandedCourses[key];
                      return (
                        <div key={subject} className="space-y-2">
                          <button 
                            onClick={() => toggleCourse(key)}
                            className="w-full text-left text-sm font-semibold text-text-primary flex items-center justify-between border-b border-border pb-1 mb-2 hover:text-primary transition-colors"
                          >
                            <span className="flex items-center gap-1.5">
                              <Folder className="h-4 w-4 text-primary" />
                              {subject}
                            </span>
                            {isExpanded ? <ChevronUp className="h-4 w-4 text-text-secondary" /> : <ChevronDown className="h-4 w-4 text-text-secondary" />}
                          </button>
                          {isExpanded && (
                            <div className="space-y-2 animate-in fade-in slide-in-from-top-1 duration-200">
                              {subjectTasks.map((task) => (
                                <TaskItem key={task.id} task={task} onToggle={toggleTask} />
                              ))}
                            </div>
                          )}
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>
            )}
          </>
        )}
      </Card>


      {/* ═══════════════════════════════════════════════════
          ROW 3 — Topic Progress (60%) + Calendar (40%)
         ═══════════════════════════════════════════════════ */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-5">
        {/* ── Left: Topic progress cards (2×3 grid) ── */}
        <div className="xl:col-span-3">
          <Card padding="lg">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="text-lg font-bold tracking-tight text-text-primary">
                📊 Tiến độ các môn học
              </h2>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => navigate('/study-plan')}
              >
                Xem lộ trình <ChevronRight className="h-3.5 w-3.5" />
              </Button>
            </div>

            {progressLoading ? (
              <div className="flex items-center justify-center gap-2 py-8 text-sm text-text-secondary">
                <Loader2 className="h-4 w-4 animate-spin" /> Đang tải tiến độ...
              </div>
            ) : courseProgress.length === 0 ? (
              <div className="flex flex-col items-center justify-center py-8 text-center">
                <Target className="h-10 w-10 text-text-secondary/50 mb-3" />
                <p className="text-sm font-semibold text-text-primary mb-1">Chưa có dữ liệu</p>
                <p className="text-xs text-text-secondary">Hãy làm bài đánh giá để xem tiến độ môn học.</p>
              </div>
            ) : (
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-2 2xl:grid-cols-3">
              {courseProgress.map((course) => {
                const isExpanded = expandedProgressCourseId === course.course_id;
                return (
                  <div
                    key={course.course_id}
                    className="overflow-hidden rounded-2xl border border-border bg-white transition-all duration-300 hover:shadow-soft hover:border-primary/20"
                  >
                    <button
                      type="button"
                      onClick={() => setExpandedProgressCourseId(isExpanded ? null : course.course_id)}
                      className="group flex w-full items-center gap-3 p-3.5 text-left"
                      aria-expanded={isExpanded}
                    >
                      <DonutProgress value={course.progress} />
                      <div className="min-w-0 flex-1">
                        <div className="flex items-center gap-1.5 mb-0.5">
                          <span className="text-base">{course.icon}</span>
                          <p className="text-sm font-semibold text-text-primary truncate group-hover:text-primary transition-colors">
                            {course.name}
                          </p>
                        </div>
                        <p className="text-[11px] text-text-secondary">
                          {course.mastered_count}/{course.total_count} chủ đề thành thạo
                        </p>
                        <div className="mt-1.5 h-1 w-full overflow-hidden rounded-full bg-gray-100">
                          <div
                            className="h-full rounded-full transition-all duration-500"
                            style={{
                              width: `${course.progress}%`,
                              backgroundColor: getProgressColor(course.progress),
                            }}
                          />
                        </div>
                      </div>
                      {isExpanded
                        ? <ChevronUp className="h-4 w-4 shrink-0 text-text-secondary" />
                        : <ChevronDown className="h-4 w-4 shrink-0 text-text-secondary" />}
                    </button>

                    {isExpanded && (
                      <div className="space-y-2 border-t border-border bg-gray-50/60 p-3">
                        {course.topics.length === 0 ? (
                          <p className="py-2 text-center text-xs text-text-secondary">
                            Chưa có dữ liệu chủ đề.
                          </p>
                        ) : course.topics.map((topic) => {
                          const levelLabel: Record<string, string> = {
                            not_started: 'Chưa học',
                            weak: 'Yếu',
                            average: 'Trung bình',
                            good: 'Tốt',
                            very_good: 'Rất tốt',
                            excellent: 'Thành thạo'
                          };
                          const level = levelLabel[topic.mastery_level] || 'Chưa học';
                          const levelClass = topic.is_mastered
                            ? 'bg-success/10 text-success'
                            : topic.status === 'not_started'
                              ? 'bg-gray-100 text-text-secondary'
                              : topic.p_know >= 0.5
                                ? 'bg-warning/10 text-warning'
                                : 'bg-danger/10 text-danger';

                          return (
                            <div key={topic.topic_id} className="rounded-xl border border-border bg-white p-2.5">
                              <div className="flex items-start justify-between gap-2">
                                <p className="text-xs font-medium text-text-primary">{topic.topic_name}</p>
                                <span className={`shrink-0 rounded-full px-1.5 py-0.5 text-[9px] font-semibold ${levelClass}`}>
                                  {level}
                                </span>
                              </div>
                              <div className="mt-2 flex items-center gap-2">
                                <div className="h-1 flex-1 overflow-hidden rounded-full bg-gray-100">
                                  <div
                                    className="h-full rounded-full bg-primary transition-all duration-500"
                                    style={{ width: `${Math.round(topic.p_know * 100)}%` }}
                                  />
                                </div>
                                <span className="text-[10px] font-semibold text-text-secondary">
                                  {Math.round(topic.p_know * 100)}%
                                </span>
                              </div>
                            </div>
                          );
                        })}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
            )}
          </Card>
        </div>

        {/* ── Right: Calendar + Upcoming ── */}
        <div className="xl:col-span-2 space-y-6">
          {/* Mini Calendar */}
          <Card padding="lg">
            <MiniCalendar />
          </Card>


        </div>
      </div>

      {/* ═══════════════════════════════════════════════════
          ROW 4 — Bài thi gần đây (lấy từ API)
         ═══════════════════════════════════════════════════ */}
      <Card padding="lg">
        <div className="mb-4 flex items-center justify-between">
          <h2 className="text-lg font-bold tracking-tight text-text-primary">
            ⏰ Bài thi gần đây
          </h2>
          <Button variant="ghost" size="sm" onClick={() => navigate('/exam-history')}>
            Xem tất cả <ChevronRight className="h-3.5 w-3.5" />
          </Button>
        </div>

        {examsLoading ? (
          <div className="flex items-center justify-center gap-2 py-8 text-sm text-text-secondary">
            <Loader2 className="h-4 w-4 animate-spin" /> Đang tải...
          </div>
        ) : recentExams.length === 0 ? (
          <div className="flex flex-col items-center justify-center py-8 text-center">
            <BookOpen className="h-10 w-10 text-text-secondary/50 mb-3" />
            <p className="text-sm font-semibold text-text-primary mb-1">Chưa có bài thi nào</p>
            <p className="text-xs text-text-secondary">Hãy làm bài đánh giá đầu tiên để bắt đầu!</p>
          </div>
        ) : (
          <div className="flex gap-3 overflow-x-auto pb-2 -mx-1 px-1 scrollbar-thin">
            {recentExams.map((exam) => {
              // Xác định màu sắc dựa trên điểm số
              const scoreColor = exam.score >= 0.8 ? 'text-success' : exam.score >= 0.5 ? 'text-warning' : 'text-danger';
              const scoreBg = exam.score >= 0.8 ? 'bg-success/10' : exam.score >= 0.5 ? 'bg-warning/10' : 'bg-danger/10';
              return (
                <div
                  key={exam.id}
                  onClick={() => navigate(`/exam-history/${exam.id}`)}
                  className="flex-shrink-0 w-56 rounded-2xl border border-border bg-white p-4 transition-all duration-300 hover:-translate-y-1 hover:shadow-soft hover:border-primary/20 cursor-pointer"
                >
                  {/* Điểm số dạng tròn */}
                  <div className={`inline-flex items-center justify-center h-10 w-10 rounded-full ${scoreBg} mb-2`}>
                    <span className={`text-sm font-bold ${scoreColor}`}>
                      {Math.round(exam.score * 100)}%
                    </span>
                  </div>
                  <p className="text-sm font-semibold text-text-primary leading-snug line-clamp-1 mb-0.5">
                    {exam.examName}
                  </p>
                  <p className="text-[11px] text-text-secondary mb-1.5">
                    {exam.courseName}
                  </p>
                  <div className="flex items-center justify-between text-[11px] text-text-secondary">
                    <span className="flex items-center gap-1">
                      <Clock className="h-3 w-3" />
                      {timeAgo(exam.submittedAt)}
                    </span>
                    <span>{exam.correctCount}/{exam.totalQuestions} đúng</span>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </Card>
    </div>
  );
}
