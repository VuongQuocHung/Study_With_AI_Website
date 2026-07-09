import { useState, useEffect, useMemo } from 'react';
import { Card, Badge, ProgressBar, Button, Tag } from '../components/ui';
import { BookOpen, TrendingUp, Award, Clock, Loader2, ChevronDown, ChevronUp } from 'lucide-react';
import { fetchCourseProgress } from '../api/assessment';
import type { CourseProgressItem } from '../api/assessment';

export default function HomePage() {
  const [courseProgress, setCourseProgress] = useState<CourseProgressItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [expandedCourseId, setExpandedCourseId] = useState<string | null>(null);

  // Parse user info from localStorage to get the name
  const userStr = localStorage.getItem('user');
  const user = userStr ? JSON.parse(userStr) : null;
  const fullName = user?.full_name || 'Học viên';

  useEffect(() => {
    let cancelled = false;
    let retryTimer: ReturnType<typeof setTimeout> | undefined;

    const loadEnrollments = async (retry = 0) => {
      try {
        const res = await fetchCourseProgress();
        if (cancelled) return;
        setCourseProgress(res.courses);

        const isPending = res.courses.some(course => course.progress_status === 'pending');
        if (isPending && retry < 5) {
          retryTimer = setTimeout(() => loadEnrollments(retry + 1), 1500);
        } else {
          setLoading(false);
        }
      } catch (err) {
        console.error('Lỗi khi lấy tiến độ môn học:', err);
        if (!cancelled) setLoading(false);
      }
    };

    loadEnrollments();
    return () => {
      cancelled = true;
      if (retryTimer) clearTimeout(retryTimer);
    };
  }, []);

  // Calculate dynamic stats
  const statsData = useMemo(() => {
    const totalCourses = courseProgress.length;
    let totalMastered = 0;
    let totalTopics = 0;

    courseProgress.forEach((c) => {
      totalMastered += c.mastered_count;
      totalTopics += c.total_count;
    });

    const overallProgress = totalTopics > 0 ? Math.round((totalMastered / totalTopics) * 100) : 0;

    return [
      { label: 'Khóa học', value: totalCourses.toString(), icon: <BookOpen className="h-5 w-5" />, color: 'text-secondary' },
      { label: 'Tiến trình', value: `${overallProgress}%`, icon: <TrendingUp className="h-5 w-5" />, color: 'text-success' },
      { label: 'Thành tích', value: totalMastered.toString(), icon: <Award className="h-5 w-5" />, color: 'text-warning' },
      // Giờ học hiện tại chưa có API thống kê tổng nên có thể để tạm hoặc lấy số liệu ước tính
      { label: 'Giờ học', value: `${Math.round(totalMastered * 0.5)}h`, icon: <Clock className="h-5 w-5" />, color: 'text-primary' },
    ];
  }, [courseProgress]);

  return (
    <div className="space-y-6 animate-fade-in-up">
      {/* Welcome */}
      <div>
        <h1 className="text-3xl font-extrabold tracking-tight text-transparent bg-clip-text bg-gradient-to-r from-primary to-primary-dark pb-1">
          Xin chào, {fullName} 👋
        </h1>
        <p className="mt-1 text-sm text-text-secondary leading-relaxed">
          Chào mừng bạn quay trở lại. Hãy tiếp tục lộ trình học tập của mình nhé!
        </p>
      </div>

      {/* Stats */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {statsData.map((s) => (
          <Card key={s.label} hover>
            <div className="flex items-center gap-4 group">
              <div className={`flex h-12 w-12 items-center justify-center rounded-2xl bg-gradient-to-br from-gray-50 to-gray-100 ${s.color} shadow-sm group-hover:scale-110 transition-transform duration-300`}>
                {s.icon}
              </div>
              <div>
                <p className="text-2xl font-bold text-text-primary">
                  {loading ? <Loader2 className="h-5 w-5 animate-spin text-gray-400" /> : s.value}
                </p>
                <p className="text-xs text-text-secondary">{s.label}</p>
              </div>
            </div>
          </Card>
        ))}
      </div>

      {/* Courses */}
      <Card>
        <div className="mb-4 flex items-center justify-between">
          <h2 className="text-lg font-bold tracking-tight text-text-primary">Khóa học đang theo dõi</h2>
          <Button variant="ghost" size="sm">Xem tất cả</Button>
        </div>
        
        {loading ? (
          <div className="flex justify-center py-8">
            <Loader2 className="h-6 w-6 animate-spin text-text-secondary" />
          </div>
        ) : courseProgress.length === 0 ? (
          <div className="flex flex-col items-center justify-center py-8 text-center text-text-secondary">
            <BookOpen className="h-10 w-10 mb-3 opacity-50" />
            <p>Chưa có dữ liệu khóa học</p>
          </div>
        ) : (
          <div className="space-y-4">
            {courseProgress.map((c) => {
              const isExpanded = expandedCourseId === c.course_id;
              return (
                <div key={c.course_id} className="overflow-hidden rounded-2xl border border-border bg-white transition-all duration-300 hover:shadow-soft hover:border-primary/20">
                  <button
                    type="button"
                    className="flex w-full items-center gap-4 p-4 text-left"
                    onClick={() => setExpandedCourseId(isExpanded ? null : c.course_id)}
                    aria-expanded={isExpanded}
                  >
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center gap-2">
                        <span className="text-xl">{c.icon}</span>
                        <p className="text-sm font-semibold text-text-primary">{c.name}</p>
                        <Badge variant={c.progress >= 80 ? 'success' : c.progress >= 50 ? 'warning' : c.progress >= 30 ? 'info' : 'danger'}>
                          {c.progress >= 80 ? 'Tốt' : c.progress >= 50 ? 'Đang học' : c.progress >= 30 ? 'Chậm' : 'Cần cải thiện'}
                        </Badge>
                      </div>
                      <div className="mt-1.5 flex items-center gap-2">
                        <Tag label={`${c.mastered_count}/${c.total_count} chủ đề thành thạo`} color="secondary" />
                      </div>
                      <div className="mt-3">
                        <ProgressBar value={c.progress} showLabel size="sm" />
                      </div>
                    </div>
                    {isExpanded
                      ? <ChevronUp className="h-5 w-5 shrink-0 text-text-secondary" />
                      : <ChevronDown className="h-5 w-5 shrink-0 text-text-secondary" />}
                  </button>

                  {isExpanded && (
                    <div className="border-t border-border bg-gray-50/60 px-4 py-3">
                      {c.topics.length === 0 ? (
                        <p className="py-3 text-center text-sm text-text-secondary">
                          Chưa có dữ liệu chủ đề cho môn học này.
                        </p>
                      ) : (
                        <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
                          {c.topics.map((topic) => {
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
                              <div key={topic.topic_id} className="rounded-xl border border-border bg-white p-3">
                                <div className="flex items-start justify-between gap-2">
                                  <p className="text-sm font-medium text-text-primary">{topic.topic_name}</p>
                                  <span className={`shrink-0 rounded-full px-2 py-0.5 text-[10px] font-semibold ${levelClass}`}>
                                    {level}
                                  </span>
                                </div>
                                <div className="mt-2 flex items-center justify-between text-xs text-text-secondary">
                                  <span>Mức thành thạo</span>
                                  <span className="font-semibold text-text-primary">
                                    {Math.round(topic.p_know * 100)}%
                                  </span>
                                </div>
                                <div className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-gray-100">
                                  <div
                                    className="h-full rounded-full bg-primary transition-all duration-500"
                                    style={{ width: `${Math.round(topic.p_know * 100)}%` }}
                                  />
                                </div>
                              </div>
                            );
                          })}
                        </div>
                      )}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </Card>
    </div>
  );
}
