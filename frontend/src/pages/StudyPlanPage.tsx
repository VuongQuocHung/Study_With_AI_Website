import { useState, useEffect, useRef, useMemo } from 'react';
import { Card, Badge, Button, ProgressBar } from '../components/ui';
import { studyPlanData } from '../data/studyPlanData';
import type { StudyTopic, TopicLevel, TopicStatus } from '../data/studyPlanData';
import {
  Sparkles, Clock, CreditCard, HelpCircle, ArrowRight,
  CheckCircle2, Lock, BookOpen, Filter, ArrowUpDown,
  Play, RotateCcw,
} from 'lucide-react';

// ============================================================
// Constants & Helpers
// ============================================================
type FilterTab = 'all' | 'not-started' | 'in-progress' | 'completed';
type SortOption = 'priority' | 'alphabetical' | 'time';

const filterTabs: { key: FilterTab; label: string }[] = [
  { key: 'all', label: 'Tất cả' },
  { key: 'not-started', label: 'Chưa học' },
  { key: 'in-progress', label: 'Đang học' },
  { key: 'completed', label: 'Hoàn thành' },
];

const sortOptions: { key: SortOption; label: string }[] = [
  { key: 'priority', label: 'Theo ưu tiên' },
  { key: 'alphabetical', label: 'Theo bảng chữ cái' },
  { key: 'time', label: 'Theo thời gian' },
];

const levelVariant: Record<TopicLevel, 'danger' | 'warning' | 'success'> = {
  'Yếu': 'danger',
  'Trung bình': 'warning',
  'Tốt': 'success',
};

const levelBgColor: Record<TopicLevel, string> = {
  'Yếu': 'bg-danger/10 text-danger border-danger/20',
  'Trung bình': 'bg-warning/10 text-warning border-warning/20',
  'Tốt': 'bg-success/10 text-success border-success/20',
};

const statusConfig: Record<TopicStatus, { label: string; icon: React.ReactNode; color: string }> = {
  'locked': {
    label: 'Chưa mở khóa',
    icon: <Lock className="h-3.5 w-3.5" />,
    color: 'text-text-secondary',
  },
  'available': {
    label: 'Sẵn sàng',
    icon: <Play className="h-3.5 w-3.5" />,
    color: 'text-secondary',
  },
  'in-progress': {
    label: 'Đang học',
    icon: <RotateCcw className="h-3.5 w-3.5" />,
    color: 'text-primary',
  },
  'completed': {
    label: 'Hoàn thành',
    icon: <CheckCircle2 className="h-3.5 w-3.5" />,
    color: 'text-success',
  },
};

function getProgressBarColor(status: TopicStatus): string {
  if (status === 'completed') return 'bg-success';
  if (status === 'in-progress') return 'bg-primary';
  return 'bg-gray-300';
}

function getActionButton(topic: StudyTopic) {
  if (topic.status === 'completed') {
    return (
      <Button
        variant="ghost"
        size="sm"
        disabled
        className="!text-success !bg-success/10 !cursor-default !opacity-100"
      >
        <CheckCircle2 className="h-4 w-4" />
        Hoàn thành
      </Button>
    );
  }
  if (topic.status === 'in-progress') {
    return (
      <Button variant="primary" size="sm" icon={<ArrowRight className="h-4 w-4" />}>
        Tiếp tục →
      </Button>
    );
  }
  if (topic.status === 'available') {
    return (
      <Button variant="primary" size="sm" icon={<BookOpen className="h-4 w-4" />}>
        Bắt đầu ôn tập →
      </Button>
    );
  }
  // locked
  return (
    <Button variant="ghost" size="sm" disabled className="!opacity-50">
      <Lock className="h-4 w-4" />
      Chưa mở khóa
    </Button>
  );
}

function filterTopics(topics: StudyTopic[], filter: FilterTab): StudyTopic[] {
  switch (filter) {
    case 'not-started':
      return topics.filter((t) => t.status === 'locked' || t.status === 'available');
    case 'in-progress':
      return topics.filter((t) => t.status === 'in-progress');
    case 'completed':
      return topics.filter((t) => t.status === 'completed');
    default:
      return topics;
  }
}

function sortTopics(topics: StudyTopic[], sort: SortOption): StudyTopic[] {
  const copy = [...topics];
  switch (sort) {
    case 'alphabetical':
      return copy.sort((a, b) => a.name.localeCompare(b.name, 'vi'));
    case 'time':
      return copy.sort((a, b) => b.estimatedDays - a.estimatedDays);
    default:
      return copy.sort((a, b) => a.order - b.order);
  }
}

// ============================================================
// Sidebar TOC Component (Sticky, desktop only)
// ============================================================
interface SidebarTOCProps {
  topics: StudyTopic[];
  activeTopicId: string | null;
  onTopicClick: (id: string) => void;
}

function SidebarTOC({ topics, activeTopicId, onTopicClick }: SidebarTOCProps) {
  const statusDotColor: Record<TopicStatus, string> = {
    'locked': 'bg-gray-300',
    'available': 'bg-secondary',
    'in-progress': 'bg-primary',
    'completed': 'bg-success',
  };

  return (
    <aside className="hidden xl:block w-[220px] flex-shrink-0">
      <div className="sticky top-24">
        <Card padding="md">
          <h3 className="text-xs font-bold uppercase tracking-wider text-text-secondary mb-3">
            Mục lục
          </h3>
          <nav className="space-y-1">
            {topics.map((topic) => (
              <button
                key={topic.id}
                onClick={() => onTopicClick(topic.id)}
                className={`w-full flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-left text-sm transition-all duration-150 ${
                  activeTopicId === topic.id
                    ? 'bg-primary/10 text-primary font-medium'
                    : 'text-text-secondary hover:bg-gray-50 hover:text-text-primary'
                }`}
              >
                <span
                  className={`h-2 w-2 flex-shrink-0 rounded-full ${statusDotColor[topic.status]}`}
                />
                <span className="truncate">{topic.name}</span>
              </button>
            ))}
          </nav>

          {/* Legend */}
          <div className="mt-4 pt-3 border-t border-border">
            <p className="text-[10px] font-semibold uppercase tracking-wider text-text-secondary mb-2">
              Trạng thái
            </p>
            <div className="space-y-1.5">
              {(['completed', 'in-progress', 'available', 'locked'] as TopicStatus[]).map((s) => (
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
}

function TimelineNode({ topic, isLast, visible, index }: TimelineNodeProps) {
  const statusInfo = statusConfig[topic.status];

  return (
    <div
      id={`topic-${topic.id}`}
      className={`relative flex gap-4 md:gap-6 transition-all duration-700 ease-out ${
        visible ? 'opacity-100 translate-y-0' : 'opacity-0 translate-y-6'
      }`}
      style={{ transitionDelay: `${index * 100}ms`, scrollMarginTop: '100px' }}
    >
      {/* ── Left: Circle + connector line ── */}
      <div className="flex flex-col items-center flex-shrink-0">
        {/* Circle with order number */}
        <div
          className={`relative z-10 flex h-10 w-10 items-center justify-center rounded-full text-sm font-bold shadow-sm transition-all duration-300 ${
            topic.status === 'completed'
              ? 'bg-success text-white shadow-success/30'
              : topic.status === 'in-progress'
              ? 'bg-primary text-white shadow-primary/30 animate-pulse'
              : topic.status === 'available'
              ? 'bg-white text-primary border-2 border-primary'
              : 'bg-gray-100 text-text-secondary border-2 border-gray-200'
          }`}
        >
          {topic.status === 'completed' ? (
            <CheckCircle2 className="h-5 w-5" />
          ) : (
            topic.order
          )}
        </div>

        {/* Connector line */}
        {!isLast && (
          <div className="w-0.5 flex-1 my-1 min-h-[20px] bg-gradient-to-b from-border to-border/30" />
        )}
      </div>

      {/* ── Right: Content Card ── */}
      <div className="flex-1 pb-8">
        <Card
          padding="md"
          className={`transition-all duration-200 hover:shadow-md ${
            topic.status === 'in-progress'
              ? 'border-primary/30 bg-primary/[0.02] shadow-sm'
              : topic.status === 'completed'
              ? 'border-success/20 bg-success/[0.02]'
              : topic.status === 'locked'
              ? 'opacity-75'
              : ''
          }`}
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

          {/* Sub-topic chips */}
          <div className="flex flex-wrap gap-1.5 mb-3">
            {topic.subtopics.map((sub) => (
              <span
                key={sub}
                className="inline-flex items-center rounded-md bg-gray-50 border border-border px-2 py-0.5 text-xs font-medium text-text-secondary transition-colors hover:bg-gray-100"
              >
                {sub}
              </span>
            ))}
          </div>

          {/* Info row */}
          <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-text-secondary mb-3">
            <span className="flex items-center gap-1">
              <Clock className="h-3.5 w-3.5" />
              Thời gian dự kiến: {topic.estimatedDays} ngày
            </span>
            <span className="flex items-center gap-1">
              <CreditCard className="h-3.5 w-3.5" />
              {topic.flashcardCount} flashcard
            </span>
            <span className="flex items-center gap-1">
              <HelpCircle className="h-3.5 w-3.5" />
              {topic.miniQuizCount} mini quiz
            </span>
          </div>

          {/* Progress bar */}
          <div className="mb-3">
            <div className="flex items-center justify-between mb-1">
              <span className="text-xs text-text-secondary font-medium">Tiến độ</span>
              <span className={`text-xs font-bold ${
                topic.progress === 100 ? 'text-success' :
                topic.progress > 0 ? 'text-primary' : 'text-text-secondary'
              }`}>
                {topic.progress}%
              </span>
            </div>
            <ProgressBar
              value={topic.progress}
              color={getProgressBarColor(topic.status)}
              size="sm"
            />
          </div>

          {/* Action button */}
          <div className="flex justify-end">
            {getActionButton(topic)}
          </div>
        </Card>
      </div>
    </div>
  );
}

// ============================================================
// Main Page Component
// ============================================================
export default function StudyPlanPage() {
  const [activeFilter, setActiveFilter] = useState<FilterTab>('all');
  const [sortBy, setSortBy] = useState<SortOption>('priority');
  const [showSortDropdown, setShowSortDropdown] = useState(false);
  const [activeTopicId, setActiveTopicId] = useState<string | null>(null);
  const [visibleNodes, setVisibleNodes] = useState<Set<string>>(new Set());

  const sortDropdownRef = useRef<HTMLDivElement>(null);
  const observerRef = useRef<IntersectionObserver | null>(null);
  const plan = studyPlanData;

  // ── Process topics (filter + sort) ──
  const processedTopics = useMemo(() => {
    const filtered = filterTopics(plan.topics, activeFilter);
    return sortTopics(filtered, sortBy);
  }, [plan.topics, activeFilter, sortBy]);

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

  // ── IntersectionObserver for scroll-triggered animations & active TOC ──
  useEffect(() => {
    observerRef.current = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          const id = entry.target.getAttribute('data-topic-id');
          if (!id) return;

          if (entry.isIntersecting) {
            setVisibleNodes((prev) => new Set(prev).add(id));
            // Update active topic when at least 30% visible
            if (entry.intersectionRatio >= 0.3) {
              setActiveTopicId(id);
            }
          }
        });
      },
      { threshold: [0.1, 0.3], rootMargin: '-80px 0px -40% 0px' }
    );

    // Observe after a small delay to let DOM mount
    const timer = setTimeout(() => {
      document.querySelectorAll('[data-topic-id]').forEach((el) => {
        observerRef.current?.observe(el);
      });
    }, 100);

    return () => {
      clearTimeout(timer);
      observerRef.current?.disconnect();
    };
  }, [processedTopics]);

  // ── Scroll to topic ──
  function scrollToTopic(topicId: string) {
    const el = document.getElementById(`topic-${topicId}`);
    if (el) {
      el.scrollIntoView({ behavior: 'smooth', block: 'start' });
      setActiveTopicId(topicId);
    }
  }

  // ── Summary stats ──
  const completedCount = plan.topics.filter((t) => t.status === 'completed').length;
  const inProgressCount = plan.topics.filter((t) => t.status === 'in-progress').length;
  const overallProgress = Math.round(
    plan.topics.reduce((acc, t) => acc + t.progress, 0) / plan.topics.length
  );

  return (
    <div className="pb-8">
      {/* ═══════════════════════════════════════════════════
          Page Header
         ═══════════════════════════════════════════════════ */}
      <div className="mb-6">
        <div className="flex flex-wrap items-center gap-3 mb-2">
          <h1 className="text-2xl font-bold tracking-tight text-text-primary">
            Lộ trình Ôn tập Cá nhân hóa
          </h1>
          {/* AI Generated badge */}
          <span className="inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold text-white shadow-sm"
            style={{ background: 'linear-gradient(135deg, #8B5CF6, #6D28D9, #7C3AED)' }}
          >
            <Sparkles className="h-3.5 w-3.5" />
            AI Generated
          </span>
        </div>
        <p className="text-sm text-text-secondary leading-relaxed">
          Dựa trên kết quả đánh giá ngày {plan.assessmentDate} •{' '}
          {plan.topicCount} chủ đề • Dự kiến {plan.estimatedTotalDays} ngày
        </p>
      </div>

      {/* ═══════════════════════════════════════════════════
          Summary Cards
         ═══════════════════════════════════════════════════ */}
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
              <p className="text-xl font-bold text-text-primary">{inProgressCount}</p>
              <p className="text-xs text-text-secondary">Đang học</p>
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
              <p className="text-xs text-text-secondary">Hoàn thành</p>
            </div>
          </div>
        </Card>
        <Card padding="sm" hover>
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-warning/10 text-warning">
              <Clock className="h-5 w-5" />
            </div>
            <div>
              <p className="text-xl font-bold text-text-primary">{overallProgress}%</p>
              <p className="text-xs text-text-secondary">Tổng tiến độ</p>
            </div>
          </div>
        </Card>
      </div>

      {/* ═══════════════════════════════════════════════════
          Filter Bar
         ═══════════════════════════════════════════════════ */}
      <div className="flex flex-wrap items-center justify-between gap-3 mb-6">
        {/* Tabs */}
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

        {/* Sort dropdown */}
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
                  onClick={() => {
                    setSortBy(option.key);
                    setShowSortDropdown(false);
                  }}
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

      {/* ═══════════════════════════════════════════════════
          Main Content: Timeline + Sidebar TOC
         ═══════════════════════════════════════════════════ */}
      <div className="flex gap-6">
        {/* Timeline */}
        <div className="flex-1 min-w-0">
          {processedTopics.length === 0 ? (
            <Card padding="lg" className="text-center">
              <Filter className="h-10 w-10 mx-auto text-text-secondary/50 mb-3" />
              <p className="text-sm font-semibold text-text-primary mb-1">
                Không có chủ đề nào
              </p>
              <p className="text-xs text-text-secondary">
                Thử thay đổi bộ lọc để xem các chủ đề khác.
              </p>
            </Card>
          ) : (
            <div className="relative">
              {processedTopics.map((topic, idx) => (
                <div key={topic.id} data-topic-id={topic.id}>
                  <TimelineNode
                    topic={topic}
                    isLast={idx === processedTopics.length - 1}
                    visible={visibleNodes.has(topic.id)}
                    index={idx}
                  />
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Sticky Sidebar TOC */}
        <SidebarTOC
          topics={plan.topics}
          activeTopicId={activeTopicId}
          onTopicClick={scrollToTopic}
        />
      </div>
    </div>
  );
}
