import { useState, useEffect, useRef, useMemo } from 'react';
import { useNavigate } from 'react-router-dom';
import { Card, Button, ProgressBar, CollapsibleFolder } from '../components/ui';
import { buildStudyPlanFromApi, buildStudyPlanFromSession } from '../data/studyPlanData';
import type { StudyTopic, TopicLevel, TopicStatus, StudyPlan } from '../data/studyPlanData';
import { fetchStudyPlan, fetchStudySession } from '../api/assessment';
import {
  Sparkles, ArrowRight,
  CheckCircle2, BookOpen, Filter, ArrowUpDown,
  Play, RotateCcw, Loader2, AlertCircle, Layers, Lock, Clock
} from 'lucide-react';

// ============================================================
// Constants & Helpers
// ============================================================
type FilterTab = 'all' | 'available' | 'completed';
type SortOption = 'priority' | 'alphabetical' | 'mastery';
type ActivityMode = 'theory' | 'flashcard';

const filterTabs: { key: FilterTab; label: string }[] = [
  { key: 'all', label: 'Tất cả' },
  { key: 'available', label: 'Cần ôn' },
  { key: 'completed', label: 'Đã chắc' },
];

const sortOptions: { key: SortOption; label: string }[] = [
  { key: 'priority', label: 'Theo ưu tiên' },
  { key: 'alphabetical', label: 'Theo bảng chữ cái' },
  { key: 'mastery', label: 'Theo mức độ thành thạo' },
];

const levelBgColor: Record<TopicLevel, string> = {
  'Yếu': 'bg-danger/10 text-danger border-danger/20',
  'Trung bình': 'bg-warning/10 text-warning border-warning/20',
  'Tốt': 'bg-success/10 text-success border-success/20',
  'Thành thạo': 'bg-success/10 text-success border-success/20',
};

const statusConfig: Record<TopicStatus, { label: string; icon: React.ReactNode; color: string }> = {
  'available': {
    label: 'Cần ôn',
    icon: <Play className="h-3.5 w-3.5" />,
    color: 'text-secondary',
  },
  'locked': {
    label: 'Chưa tới hạn',
    icon: <Lock className="h-3.5 w-3.5" />,
    color: 'text-text-secondary',
  },
  'completed': {
    label: 'Đã chắc',
    icon: <CheckCircle2 className="h-3.5 w-3.5" />,
    color: 'text-success',
  },
};

const MASTERY_GREEN_THRESHOLD = 80;

function isHighMastery(progress: number): boolean {
  return progress >= MASTERY_GREEN_THRESHOLD;
}

function getMasteryTextColor(progress: number): string {
  return isHighMastery(progress) ? 'text-success' : 'text-danger';
}

function getMasteryBarColor(progress: number): string {
  return isHighMastery(progress) ? 'bg-success' : 'bg-danger';
}

function getMasteryCardClass(progress: number): string {
  return isHighMastery(progress)
    ? 'border-success/20 bg-success/[0.02]'
    : 'border-danger/20 bg-danger/[0.02]';
}

function getActiveQuizCooldownUntil(topic: StudyTopic, nowMs: number): string | null {
  if (!topic.quizCooldownUntil) return null;
  const cooldownMs = new Date(topic.quizCooldownUntil).getTime();
  if (!Number.isFinite(cooldownMs) || cooldownMs <= nowMs) return null;
  return topic.quizCooldownUntil;
}

function formatUnlockTime(iso: string): string {
  return new Date(iso).toLocaleTimeString('vi-VN', {
    hour: '2-digit',
    minute: '2-digit',
  });
}

function getActionButton(topic: StudyTopic, onStart: () => void, isOpen: boolean) {
  if (topic.status === 'completed') {
    return (
      <Button
        variant="outline"
        size="sm"
        icon={<CheckCircle2 className="h-4 w-4" />}
        onClick={onStart}
      >
        {isOpen ? 'Ẩn lựa chọn' : 'Ôn thêm / Quiz'}
      </Button>
    );
  }
  if (topic.status === 'locked') {
    return (
      <Button
        variant="outline"
        size="sm"
        icon={<Lock className="h-4 w-4" />}
        onClick={onStart}
      >
        {isOpen ? 'Ẩn lựa chọn' : 'Làm quiz'}
      </Button>
    );
  }
  return (
    <Button variant="primary" size="sm" icon={<BookOpen className="h-4 w-4" />} onClick={onStart}>
      {isOpen ? 'Ẩn lựa chọn' : topic.isStale ? 'Ôn lại →' : 'Bắt đầu ôn tập →'}
    </Button>
  );
}

function filterTopics(topics: StudyTopic[], filter: FilterTab, nowMs: number): StudyTopic[] {
  if (filter === 'all') return topics;
  if (filter === 'available') {
    return topics.filter((t) => t.status === 'available' || Boolean(getActiveQuizCooldownUntil(t, nowMs)));
  }
  return topics.filter((t) => t.status === filter);
}

function sortTopics(topics: StudyTopic[], sort: SortOption): StudyTopic[] {
  const copy = [...topics];
  switch (sort) {
    case 'alphabetical':
      return copy.sort((a, b) => a.name.localeCompare(b.name, 'vi'));
    case 'mastery':
      return copy.sort((a, b) => a.pMastery - b.pMastery);
    default:
      return copy.sort((a, b) => a.order - b.order);
  }
}

// ============================================================
// Sidebar TOC Component (Sticky, desktop only)
// ============================================================
interface SidebarTOCProps {
  courses: { name: string; available: number; locked: number; completed: number }[];
  onCourseClick: (name: string) => void;
}

function SidebarTOC({ courses, onCourseClick }: SidebarTOCProps) {
  const statusDotColor: Record<TopicStatus, string> = {
    'available': 'bg-secondary',
    'locked': 'bg-gray-300',
    'completed': 'bg-success',
  };

  return (
    <aside className="hidden xl:block w-[220px] flex-shrink-0">
      <div className="sticky top-24">
        <Card padding="md">
          <h3 className="text-xs font-bold uppercase tracking-wider text-text-secondary mb-3">
            Môn học
          </h3>
          <nav className="space-y-1">
            {courses.map((course) => (
              <button
                key={course.name}
                onClick={() => onCourseClick(course.name)}
                className="w-full flex items-center justify-between rounded-lg px-2.5 py-2 text-left text-sm transition-all duration-150 text-text-secondary hover:bg-gray-50 hover:text-text-primary"
              >
                <span className="truncate flex-1" title={course.name}>{course.name}</span>
                {course.available > 0 && (
                  <span className="ml-2 flex-shrink-0 text-[10px] font-bold bg-secondary/10 text-secondary px-1.5 py-0.5 rounded-full">
                    {course.available}
                  </span>
                )}
              </button>
            ))}
          </nav>

          {/* Legend */}
          <div className="mt-4 pt-3 border-t border-border">
            <p className="text-[10px] font-semibold uppercase tracking-wider text-text-secondary mb-2">
              Trạng thái
            </p>
            <div className="space-y-1.5">
              {(['available', 'locked', 'completed'] as TopicStatus[]).map((s) => (
                <div key={s} className="flex items-center gap-2 text-xs text-text-secondary">
                  <span className={`h-2 w-2 rounded-full ${statusDotColor[s]}`} />
                  {statusConfig[s].label}
                </div>
              ))}
            </div>
          </div>
        </Card>
      </div>
    </aside>
  );
}

// ============================================================
// Timeline Node Component
// ============================================================
interface TimelineNodeProps {
  topic: StudyTopic;
  isLast: boolean;
  visible: boolean;
  index: number;
  onStart: () => void;
  isActivityOpen: boolean;
  onOpenActivity: (mode: ActivityMode) => void;
  nowMs: number;
}

function ActivityChoices({
  onOpenActivity,
  topicId,
  sessionId,
  isLocked,
  quizCooldownUntil,
  nowMs,
}: {
  onOpenActivity: (mode: ActivityMode) => void;
  topicId: string;
  sessionId?: string | null;
  isLocked?: boolean;
  quizCooldownUntil?: string | null;
  nowMs: number;
}) {
  const navigate = useNavigate();
  const quizSessionId = isLocked ? null : sessionId;
  const quizPath = quizSessionId
    ? `/study-quiz/${topicId}?session_id=${encodeURIComponent(quizSessionId)}`
    : `/study-quiz/${topicId}`;
  const lockedChoiceClass = isLocked ? 'opacity-50 cursor-not-allowed hover:translate-y-0 hover:shadow-none' : '';
  const cooldownMs = quizCooldownUntil ? new Date(quizCooldownUntil).getTime() : NaN;
  const isQuizCoolingDown = Number.isFinite(cooldownMs) && cooldownMs > nowMs;
  const quizCooldownClass = isQuizCoolingDown ? 'opacity-60 cursor-not-allowed hover:translate-y-0 hover:shadow-none' : '';
  return (
    <div className="mt-4 grid gap-3 md:grid-cols-3">
      <button
        type="button"
        disabled={isLocked}
        onClick={() => onOpenActivity('theory')}
        className={`group flex min-h-[104px] flex-col justify-between rounded-xl border border-primary/15 bg-primary/5 p-4 text-left transition-all hover:-translate-y-0.5 hover:border-primary/40 hover:bg-primary/10 hover:shadow-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/30 ${lockedChoiceClass}`}
      >
        <span className="flex items-center justify-between gap-3">
          <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-white text-primary shadow-sm">
            <BookOpen className="h-4.5 w-4.5" />
          </span>
          <ArrowRight className="h-4 w-4 text-primary opacity-60 transition-transform group-hover:translate-x-0.5" />
        </span>
        <span>
          <span className="block text-sm font-bold text-text-primary">Ôn tập lý thuyết</span>
          <span className="mt-1 block text-xs leading-relaxed text-text-secondary">Bài học trọng tâm</span>
        </span>
      </button>

      <button
        type="button"
        disabled={isLocked}
        onClick={() => onOpenActivity('flashcard')}
        className={`group flex min-h-[104px] flex-col justify-between rounded-xl border border-secondary/15 bg-secondary/5 p-4 text-left transition-all hover:-translate-y-0.5 hover:border-secondary/40 hover:bg-secondary/10 hover:shadow-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-secondary/30 ${lockedChoiceClass}`}
      >
        <span className="flex items-center justify-between gap-3">
          <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-white text-secondary shadow-sm">
            <Layers className="h-4.5 w-4.5" />
          </span>
          <ArrowRight className="h-4 w-4 text-secondary opacity-60 transition-transform group-hover:translate-x-0.5" />
        </span>
        <span>
          <span className="block text-sm font-bold text-text-primary">Flashcard</span>
          <span className="mt-1 block text-xs leading-relaxed text-text-secondary">Ghi nhớ nhanh</span>
        </span>
      </button>

      <button
        type="button"
        disabled={isQuizCoolingDown}
        onClick={() => navigate(quizPath)}
        className={`group flex min-h-[104px] flex-col justify-between rounded-xl border border-success/15 bg-success/5 p-4 text-left transition-all hover:-translate-y-0.5 hover:border-success/40 hover:bg-success/10 hover:shadow-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-success/30 ${quizCooldownClass}`}
      >
        <span className="flex items-center justify-between gap-3">
          <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-white text-success shadow-sm">
            {isQuizCoolingDown ? <Clock className="h-4.5 w-4.5" /> : <AlertCircle className="h-4.5 w-4.5" />}
          </span>
          <ArrowRight className="h-4 w-4 text-success opacity-60 transition-transform group-hover:translate-x-0.5" />
        </span>
        <span>
          <span className="block text-sm font-bold text-text-primary">
            {isQuizCoolingDown ? 'Quiz đang chờ' : 'Quiz'}
          </span>
          <span className="mt-1 block text-xs leading-relaxed text-text-secondary">
            {isQuizCoolingDown && quizCooldownUntil
              ? `Mở lại ${formatUnlockTime(quizCooldownUntil)}`
              : 'Kiểm tra nhanh'}
          </span>
        </span>
      </button>

    </div>
  );
}

function TimelineNode({ topic, isLast, visible, index, onStart, isActivityOpen, onOpenActivity, nowMs }: TimelineNodeProps) {
  const statusInfo = statusConfig[topic.status];
  const activeQuizCooldownUntil = getActiveQuizCooldownUntil(topic, nowMs);

  return (
    <div
      id={`topic-${topic.id}`}
      className={`relative flex gap-4 md:gap-6 transition-all duration-700 ease-out ${
        visible ? 'opacity-100 translate-y-0' : 'opacity-0 translate-y-6'
      }`}
      style={{ transitionDelay: `${(index % 10) * 50}ms`, scrollMarginTop: '100px' }}
    >
      {/* ── Left: Circle + connector line ── */}
      <div className="flex flex-col items-center flex-shrink-0">
        <div
          className={`relative z-10 flex h-10 w-10 items-center justify-center rounded-full text-sm font-bold shadow-sm transition-all duration-300 ${
            topic.status === 'completed'
              ? 'bg-success text-white shadow-success/30'
              : 'bg-white text-primary border-2 border-primary'
          }`}
        >
          {topic.status === 'completed' ? <CheckCircle2 className="h-5 w-5" /> : topic.order}
        </div>

        {!isLast && (
          <div className="w-0.5 flex-1 my-1 min-h-[20px] bg-gradient-to-b from-border to-border/30" />
        )}
      </div>

      {/* ── Right: Content Card ── */}
      <div className="flex-1 pb-8">
        <Card
          padding="md"
          className={`transition-all duration-200 hover:shadow-md ${getMasteryCardClass(topic.progress)}`}
        >
          {/* Header row: Title + Level tag + Status */}
          <div className="flex flex-wrap items-start justify-between gap-2 mb-2">
            <div className="flex items-center gap-2 flex-wrap">
              <span className="text-xl">{topic.icon}</span>
              <h3 className="text-base font-bold text-text-primary">{topic.name}</h3>
              <span
                className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold ${levelBgColor[topic.level]}`}
              >
                {topic.level}
              </span>
              {topic.isStale && (
                <span className="inline-flex items-center gap-1 rounded-full border border-warning/20 bg-warning/10 px-2.5 py-0.5 text-xs font-semibold text-warning">
                  <AlertCircle className="h-3 w-3" /> Lâu chưa ôn
                </span>
              )}
              {activeQuizCooldownUntil && (
                <span className="inline-flex items-center gap-1 rounded-full border border-warning/20 bg-warning/10 px-2.5 py-0.5 text-xs font-semibold text-warning">
                  <Clock className="h-3 w-3" /> Quiz lại lúc {formatUnlockTime(activeQuizCooldownUntil)}
                </span>
              )}
            </div>
            <div className={`flex items-center gap-1.5 text-xs font-medium ${statusInfo.color}`}>
              {statusInfo.icon}
              {statusInfo.label}
            </div>
          </div>

          {/* Description */}
          <p className="text-sm text-text-secondary leading-relaxed mb-3">
            {topic.description}
          </p>

          {/* Info row */}
          <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-text-secondary mb-3">
            <span>{topic.dateLabel}</span>
            <span>📖 1 bài + 10 flashcard (AI sinh khi chọn)</span>
          </div>

          {/* Progress bar */}
          <div className="mb-3">
            <div className="flex items-center justify-between mb-1">
              <span className="text-xs text-text-secondary font-medium">P(L) — mức thành thạo</span>
              <span className={`text-xs font-bold ${getMasteryTextColor(topic.progress)}`}>
                {topic.progress}%
              </span>
            </div>
            <ProgressBar value={topic.progress} color={getMasteryBarColor(topic.progress)} size="sm" />
          </div>

          <div className="flex justify-end">
            {getActionButton(topic, onStart, isActivityOpen)}
          </div>

          {isActivityOpen && (
            <ActivityChoices
              onOpenActivity={onOpenActivity}
              topicId={topic.id}
              sessionId={topic.sessionId}
              isLocked={topic.status === 'locked'}
              quizCooldownUntil={activeQuizCooldownUntil}
              nowMs={nowMs}
            />
          )}
        </Card>
      </div>
    </div>
  );
}

// ============================================================
// Main Page Component
// ============================================================
export default function StudyPlanPage() {
  const navigate = useNavigate();
  const [plan, setPlan] = useState<StudyPlan | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [activeFilter, setActiveFilter] = useState<FilterTab>('all');
  const [sortBy, setSortBy] = useState<SortOption>('priority');
  const [showSortDropdown, setShowSortDropdown] = useState(false);
  const [activityTopicId, setActivityTopicId] = useState<string | null>(null);
  const [nowMs, setNowMs] = useState(Date.now());
  
  // State for accordion
  const [expandedCourses, setExpandedCourses] = useState<Set<string>>(new Set());

  const sortDropdownRef = useRef<HTMLDivElement>(null);

  // ── Tải lộ trình thật từ BKT + FSRS ──
  useEffect(() => {
    let cancelled = false;

    fetchStudySession()
      .then((res) => {
        if (cancelled) return;
        setPlan(buildStudyPlanFromSession(res));
        setError(null);
      })
      .catch(() => fetchStudyPlan()
        .then((res) => {
          if (cancelled) return;
          setPlan(buildStudyPlanFromApi(res));
          setError(null);
        })
      )
      .catch((err: Error) => {
        if (!cancelled) setError(err.message);
      })
      .finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; };
  }, []);

  useEffect(() => {
    const hasActiveCooldown = plan?.topics.some((topic) => {
      const cooldownUntil = topic.quizCooldownUntil
        ? new Date(topic.quizCooldownUntil).getTime()
        : NaN;
      return Number.isFinite(cooldownUntil) && cooldownUntil > Date.now();
    });
    if (!hasActiveCooldown) return;

    const timer = window.setInterval(() => setNowMs(Date.now()), 30_000);
    return () => window.clearInterval(timer);
  }, [plan, nowMs]);

  // ── Process topics (filter + sort + group) ──
  const groupedTopics = useMemo(() => {
    if (!plan) return {};
    const filtered = filterTopics(plan.topics, activeFilter, nowMs);
    const sorted = sortTopics(filtered, sortBy);
    
    const groups: Record<string, StudyTopic[]> = {};
    sorted.forEach(topic => {
      const courseName = topic.subjectName || 'Khác';
      if (!groups[courseName]) groups[courseName] = [];
      groups[courseName].push(topic);
    });
    return groups;
  }, [plan, activeFilter, sortBy, nowMs]);

  const courseList = useMemo(() => {
    return Object.keys(groupedTopics).map(name => {
      const topics = groupedTopics[name];
      return {
        name,
        total: topics.length,
        available: topics.filter(t => t.status === 'available').length,
        locked: topics.filter(t => t.status === 'locked').length,
        completed: topics.filter(t => t.status === 'completed').length,
      };
    });
  }, [groupedTopics]);

  // ── Close dropdown on outside click ──
  useEffect(() => {
    function handleClickOutside(e: MouseEvent) {
      if (sortDropdownRef.current && !sortDropdownRef.current.contains(e.target as Node)) {
        setShowSortDropdown(false);
      }
    }
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  function toggleCourse(courseName: string) {
    setExpandedCourses(prev => {
      const next = new Set(prev);
      if (next.has(courseName)) next.delete(courseName);
      else next.add(courseName);
      return next;
    });
  }

  function scrollToCourse(courseName: string) {
    const el = document.getElementById(`course-${courseName.replace(/\s+/g, '-')}`);
    if (el) {
      el.scrollIntoView({ behavior: 'smooth', block: 'start' });
      setExpandedCourses(prev => new Set(prev).add(courseName));
    }
  }

  function toggleActivityChoices(topicId: string) {
    setActivityTopicId((current) => (current === topicId ? null : topicId));
  }

  function openActivity(topic: StudyTopic, mode: ActivityMode) {
    if (topic.status === 'locked') return;
    const params = new URLSearchParams({ mode });
    if (topic.sessionId) params.set('session_id', topic.sessionId);
    navigate(`/lesson/${topic.id}?${params.toString()}`);
  }

  // ── Loading / Error / Empty guards ──
  if (loading) {
    return (
      <div className="flex flex-col items-center justify-center py-24 text-center">
        <Loader2 className="h-8 w-8 animate-spin text-primary mb-4" />
        <p className="text-sm text-text-secondary">Đang tải lộ trình ôn tập từ BKT + FSRS...</p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="flex flex-col items-center justify-center py-24 text-center">
        <AlertCircle className="h-10 w-10 text-danger mb-3" />
        <p className="text-sm font-semibold text-text-primary mb-1">Không tải được lộ trình</p>
        <p className="text-xs text-text-secondary">{error}</p>
      </div>
    );
  }

  if (!plan || plan.topics.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center py-24 text-center">
        <Sparkles className="h-10 w-10 text-text-secondary/50 mb-3" />
        <p className="text-sm font-semibold text-text-primary mb-1">Chưa có dữ liệu lộ trình</p>
        <p className="text-xs text-text-secondary mb-4">
          Hãy hoàn thành một bài thi hoặc bài luyện tập để hệ thống xây dựng lộ trình ôn tập cho bạn.
        </p>
        <Button variant="primary" onClick={() => navigate('/quiz')}>
          Chọn bài thi ngay <ArrowRight className="h-4 w-4" />
        </Button>
      </div>
    );
  }

  const completedCount = plan.topics.filter((t) => t.status === 'completed').length;
  const availableCount = plan.topics.filter((t) => t.status === 'available').length;
  const lockedCount = plan.topics.filter((t) => t.status === 'locked').length;
  const overallProgress = Math.round(
    plan.topics.reduce((acc, t) => acc + t.progress, 0) / plan.topics.length
  );

  return (
    <div className="pb-8">
      {/* Page Header */}
      <div className="mb-6">
        <div className="flex flex-wrap items-center gap-3 mb-2">
          <h1 className="text-2xl font-bold tracking-tight text-text-primary">
            Lộ trình Ôn tập Cá nhân hóa
          </h1>
          <span className="inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold text-white shadow-sm"
            style={{ background: 'linear-gradient(135deg, #8B5CF6, #6D28D9, #7C3AED)' }}
          >
            <Sparkles className="h-3.5 w-3.5" />
            BKT + FSRS
          </span>
        </div>
        <p className="text-sm text-text-secondary leading-relaxed">
          {plan.topicCount} chủ đề được xếp ưu tiên theo mức độ thành thạo thực tế của bạn
        </p>
      </div>

      {/* Summary Cards */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 mb-6">
        <Card padding="sm" hover>
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-secondary/10 text-secondary">
              <BookOpen className="h-5 w-5" />
            </div>
            <div>
              <p className="text-xl font-bold text-text-primary">{plan.topicCount}</p>
              <p className="text-xs text-text-secondary">Chủ đề</p>
            </div>
          </div>
        </Card>
        <Card padding="sm" hover>
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-primary/10 text-primary">
              <RotateCcw className="h-5 w-5" />
            </div>
            <div>
              <p className="text-xl font-bold text-text-primary">{availableCount}</p>
              <p className="text-xs text-text-secondary">Cần ôn</p>
            </div>
          </div>
        </Card>
        <Card padding="sm" hover>
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gray-100 text-text-secondary">
              <Lock className="h-5 w-5" />
            </div>
            <div>
              <p className="text-xl font-bold text-text-primary">{lockedCount}</p>
              <p className="text-xs text-text-secondary">Sắp tới</p>
            </div>
          </div>
        </Card>
        <Card padding="sm" hover>
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-success/10 text-success">
              <CheckCircle2 className="h-5 w-5" />
            </div>
            <div>
              <p className="text-xl font-bold text-text-primary">{completedCount}</p>
              <p className="text-xs text-text-secondary">Đã chắc ({overallProgress}% TB)</p>
            </div>
          </div>
        </Card>
      </div>

      {/* Filter Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 mb-6">
        <div className="flex items-center gap-1 rounded-lg bg-gray-100 p-1">
          {filterTabs.map((tab) => (
            <button
              key={tab.key}
              onClick={() => setActiveFilter(tab.key)}
              className={`rounded-md px-3 py-1.5 text-sm font-medium transition-all duration-150 ${
                activeFilter === tab.key
                  ? 'bg-white text-text-primary shadow-sm'
                  : 'text-text-secondary hover:text-text-primary'
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>

        <div className="relative" ref={sortDropdownRef}>
          <button
            onClick={() => setShowSortDropdown(!showSortDropdown)}
            className="flex items-center gap-1.5 rounded-lg border border-border bg-white px-3 py-1.5 text-sm font-medium text-text-secondary transition-colors hover:bg-gray-50 hover:text-text-primary"
          >
            <ArrowUpDown className="h-3.5 w-3.5" />
            {sortOptions.find((o) => o.key === sortBy)?.label}
          </button>

          {showSortDropdown && (
            <div className="absolute right-0 top-full z-20 mt-1 w-48 rounded-xl border border-border bg-white p-1 shadow-lg animate-in fade-in slide-in-from-top-1">
              {sortOptions.map((option) => (
                <button
                  key={option.key}
                  onClick={() => { setSortBy(option.key); setShowSortDropdown(false); }}
                  className={`w-full rounded-lg px-3 py-2 text-left text-sm transition-colors ${
                    sortBy === option.key
                      ? 'bg-primary/10 text-primary font-medium'
                      : 'text-text-secondary hover:bg-gray-50 hover:text-text-primary'
                  }`}
                >
                  {option.label}
                </button>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Main Content: Courses + Sidebar TOC */}
      <div className="flex gap-6">
        <div className="flex-1 min-w-0">
          {courseList.length === 0 ? (
            <Card padding="lg" className="text-center">
              <Filter className="h-10 w-10 mx-auto text-text-secondary/50 mb-3" />
              <p className="text-sm font-semibold text-text-primary mb-1">Không có chủ đề nào</p>
              <p className="text-xs text-text-secondary">Thử thay đổi bộ lọc để xem các chủ đề khác.</p>
            </Card>
          ) : (
            <div className="relative">
              {courseList.map((course) => {
                const isExpanded = expandedCourses.has(course.name);
                const topics = groupedTopics[course.name];

                return (
                  <div key={course.name} id={`course-${course.name.replace(/\s+/g, '-')}`}>
                    <CollapsibleFolder
                      title={course.name}
                      isExpanded={isExpanded}
                      onToggle={() => toggleCourse(course.name)}
                      subtitle={
                        <div className="flex items-center gap-3 text-xs text-text-secondary mt-0.5">
                          <span>{course.total} chủ đề</span>
                          {course.available > 0 && (
                            <span className="text-secondary font-medium">{course.available} cần ôn</span>
                          )}
                          {course.locked > 0 && (
                            <span className="text-text-secondary font-medium">{course.locked} sắp tới</span>
                          )}
                        </div>
                      }
                    >
                      <div className="pl-6 md:pl-8 border-l-2 border-gray-100 ml-5 relative mt-2 mb-8">
                        {topics.map((topic, idx) => (
                          <div key={topic.id} data-topic-id={topic.id}>
                            <TimelineNode
                              topic={topic}
                              isLast={idx === topics.length - 1}
                              visible={isExpanded}
                              index={idx}
                              onStart={() => toggleActivityChoices(topic.id)}
                              isActivityOpen={activityTopicId === topic.id}
                              onOpenActivity={(mode) => openActivity(topic, mode)}
                              nowMs={nowMs}
                            />
                          </div>
                        ))}
                      </div>
                    </CollapsibleFolder>
                  </div>
                );
              })}
            </div>
          )}
        </div>

        <SidebarTOC courses={courseList} onCourseClick={scrollToCourse} />
      </div>
    </div>
  );
}
