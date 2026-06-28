import { useState, useEffect, useRef } from 'react';
import { useParams, useNavigate, useSearchParams } from 'react-router-dom';
import {
  Radar, RadarChart, PolarGrid, PolarAngleAxis, PolarRadiusAxis,
  ResponsiveContainer, Tooltip,
} from 'recharts';
import { Card, Badge, Button, Tag } from '../components/ui';
import { getResultBySubjectId, buildResultFromAssessment } from '../data/resultData';
import type { SkillResult } from '../data/resultData';
import { loadAssessmentResult, fetchExamAttemptDetails } from '../api/assessment';
import { TOPIC_META } from '../data/bktTopics';
import { getRating, type SubjectResult } from '../data/resultData';
import {
  Clock, CheckCircle2, XCircle, MinusCircle,
  ArrowRight, Download, TrendingUp, Sparkles, RotateCcw,
  ArrowLeft, Loader2,
} from 'lucide-react';

// ============================================================
// Hook: CountUp animation
// ============================================================
function useCountUp(target: number, duration = 1200) {
  const [count, setCount] = useState(0);
  const rafRef = useRef<number | null>(null);

  useEffect(() => {
    const start = performance.now();
    const animate = (now: number) => {
      const elapsed = now - start;
      const progress = Math.min(elapsed / duration, 1);
      const eased = 1 - Math.pow(1 - progress, 3);
      setCount(Math.round(eased * target));
      if (progress < 1) rafRef.current = requestAnimationFrame(animate);
    };
    rafRef.current = requestAnimationFrame(animate);
    return () => { if (rafRef.current) cancelAnimationFrame(rafRef.current); };
  }, [target, duration]);

  return count;
}

// ============================================================
// Helpers
// ============================================================
const levelVariant: Record<string, 'success' | 'warning' | 'danger'> = {
  'Thành thạo': 'success', 'Tốt': 'success', 'Trung bình': 'warning', 'Yếu': 'danger',
};
const levelColor: Record<string, string> = {
  'Thành thạo': 'bg-success', 'Tốt': 'bg-success', 'Trung bình': 'bg-warning', 'Yếu': 'bg-danger',
};
const difficultyColor: Record<string, string> = {
  'Cơ bản': 'success', 'Trung bình': 'warning', 'Nâng cao': 'danger',
};

// Group skills by difficulty
function groupByDifficulty(skills: SkillResult[]) {
  const groups: Record<string, SkillResult[]> = { 'Cơ bản': [], 'Trung bình': [], 'Nâng cao': [] };
  skills.forEach((s) => groups[s.difficulty]?.push(s));
  return groups;
}

// ============================================================
// Component chính
// ============================================================
export default function ResultPage() {
  const { subjectId } = useParams<{ subjectId: string }>();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const attemptId = searchParams.get('attemptId');

  const [customResult, setCustomResult] = useState<SubjectResult | null>(null);
  const [loading, setLoading] = useState(!!attemptId);
  const [error, setError] = useState<string | null>(null);
  const [barsVisible, setBarsVisible] = useState(false);

  // 1. Tải chi tiết lượt làm bài thi từ database nếu có attemptId
  useEffect(() => {
    if (!attemptId) return;

    setLoading(true);
    fetchExamAttemptDetails(attemptId)
      .then((detail) => {
        // Gom nhóm thống kê số câu đúng/tổng số câu theo từng topic
        const topicStats: Record<string, { correct: number; total: number }> = {};
        detail.answers.forEach((ans) => {
          const topics = ans.topic_ids || [];
          topics.forEach((t) => {
            if (!topicStats[t]) {
              topicStats[t] = { correct: 0, total: 0 };
            }
            topicStats[t].total += 1;
            if (ans.is_correct) {
              topicStats[t].correct += 1;
            }
          });
        });

        // Tạo danh sách kết quả kĩ năng tương ứng
        const skills = Object.entries(topicStats).map(([topicId, stat]) => {
          const meta = TOPIC_META[topicId];
          const percent = Math.round((stat.correct / stat.total) * 100);
          return {
            name: meta?.name ?? topicId,
            score: stat.correct,
            total: stat.total,
            percent: percent,
            level: percent >= 70 ? 'Tốt' as const : percent >= 50 ? 'Trung bình' as const : 'Yếu' as const,
            difficulty: meta?.difficulty ?? ('Trung bình' as const),
          };
        });

        const totalScore = Math.round(detail.score * 100);
        const timeMinutes = Math.max(1, Math.round(detail.durationMs / 60000));
        const skipped = detail.answers.filter(ans => !ans.selected_option_ids || ans.selected_option_ids.length === 0).length;
        const wrong = detail.totalQuestions - detail.correctCount - skipped;

        const strengths = skills.filter((s) => s.level === 'Tốt').map((s) => s.name);
        const weaknesses = skills.filter((s) => s.level === 'Yếu').map((s) => s.name);

        const aiComment = weaknesses.length > 0
          ? `Hệ thống ghi nhận bạn cần tập trung ôn tập ${weaknesses.length} chủ đề: ${weaknesses.slice(0, 3).join(', ')}${weaknesses.length > 3 ? '...' : ''}. Hãy luyện tập thêm để cải thiện điểm số.`
          : 'Chúc mừng! Bạn đã hoàn thành rất tốt bài thi này. Hãy tiếp tục phát huy ở các lần làm bài tiếp theo.';

        setCustomResult({
          subjectId: subjectId || detail.courseId,
          subjectName: detail.examName, // Hiển thị tên bài kiểm tra thay vì tên môn chung chung
          icon: detail.courseIcon || "📝",
          color: detail.courseColor || "primary",
          totalScore,
          totalMax: 100,
          correct: detail.correctCount,
          wrong,
          skipped,
          totalQuestions: detail.totalQuestions,
          timeMinutes,
          rating: getRating(totalScore),
          ratingPercent: totalScore,
          skills,
          aiComment,
          strengths,
          weaknesses,
        });
      })
      .catch((err) => {
        console.error(err);
        setError(err.message || 'Không thể tải chi tiết lượt làm bài.');
      })
      .finally(() => {
        setLoading(false);
      });
  }, [attemptId, subjectId]);

  // Kích hoạt hiệu ứng hiển thị thanh tiến trình sau khi tải xong
  useEffect(() => {
    const timer = setTimeout(() => setBarsVisible(true), 300);
    return () => clearTimeout(timer);
  }, [loading]);

  // Ưu tiên kết quả thật lưu từ QuizPage (nếu thi trực tiếp), nếu không có và không xem lịch sử thì lấy mock
  const stored = subjectId ? loadAssessmentResult(subjectId) : null;
  const fallbackResult = stored
    ? buildResultFromAssessment(subjectId!, stored)
    : getResultBySubjectId(subjectId || '');

  // Lựa chọn kết quả hiển thị (kết quả cũ hoặc kết quả từ lịch sử)
  const result = attemptId ? customResult : fallbackResult;

  // Gọi hook useCountUp trước tất cả các điều kiện return để đảm bảo thứ tự gọi hook ổn định
  const scoreToAnimate = result?.totalScore ?? 0;
  const correctToAnimate = result?.correct ?? 0;
  const animatedScore = useCountUp(scoreToAnimate, 1500);
  const animatedCorrect = useCountUp(correctToAnimate, 1200);

  // ── 2. Hiển thị trạng thái đang tải lượt làm bài ──
  if (loading) {
    return (
      <div className="flex flex-col items-center justify-center py-24 text-center">
        <Loader2 className="h-8 w-8 animate-spin text-primary mb-4" />
        <p className="text-sm text-text-secondary">Đang tải kết quả chi tiết của lượt thi...</p>
      </div>
    );
  }

  // ── 3. Hiển thị trạng thái khi gặp lỗi tải ──
  if (error) {
    return (
      <div className="mx-auto flex max-w-lg flex-col items-center justify-center py-20 text-center">
        <span className="text-5xl mb-4">⚠️</span>
        <h2 className="text-xl font-bold text-text-primary mb-2">Lỗi tải kết quả chi tiết</h2>
        <p className="text-sm text-text-secondary mb-6">{error}</p>
        <Button variant="primary" onClick={() => window.location.reload()}>
          Tải lại trang
        </Button>
      </div>
    );
  }

  // Guard: không tìm thấy kết quả
  if (!result) {
    return (
      <div className="mx-auto flex max-w-lg flex-col items-center justify-center py-20 text-center">
        <span className="text-5xl mb-4">📊</span>
        <h2 className="text-xl font-bold text-text-primary mb-2">Không tìm thấy kết quả</h2>
        <p className="text-sm text-text-secondary mb-6">
          Chưa có dữ liệu kết quả cho môn học này. Hãy làm bài đánh giá trước.
        </p>
        <Button variant="primary" onClick={() => navigate('/quiz')}>
          <ArrowLeft className="h-4 w-4" /> Quay lại danh sách môn
        </Button>
      </div>
    );
  }

  // Radar chart data — chọn top 8 skills cho radar (tránh quá đông)
  const radarSkills = result.skills.length > 8
    ? result.skills.filter((_, i) => i % Math.ceil(result.skills.length / 8) === 0).slice(0, 8)
    : result.skills;
  const radarData = radarSkills.map((s) => ({
    subject: s.name.length > 14 ? s.name.slice(0, 13) + '…' : s.name,
    fullName: s.name,
    score: s.percent,
    fullMark: 100,
  }));

  // Sorted skills (yếu → tốt)

  const groupedSkills = groupByDifficulty(result.skills);

  return (
    <div className="pb-8">
      {/* Page header */}
      <div className="mb-6 flex items-center gap-3">
        <button
          onClick={() => navigate(attemptId ? '/exam-history' : '/quiz')}
          className="flex h-9 w-9 items-center justify-center rounded-lg text-text-secondary transition-colors hover:bg-gray-100 hover:text-text-primary"
        >
          <ArrowLeft className="h-4 w-4" />
        </button>
        <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-primary/10 text-xl">
          {result.icon}
        </div>
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-text-primary">
            Kết quả: {result.subjectName}
          </h1>
          <p className="text-sm text-text-secondary">
            Phân tích năng lực chi tiết theo từng kỹ năng
          </p>
        </div>
      </div>

      {/* 2-column layout */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-5">
        {/* ====== CỘT TRÁI (60%) ====== */}
        <div className="space-y-6 lg:col-span-3">

          {/* Section 1 — Tổng quan */}
          <Card padding="lg" className="relative overflow-hidden">
            <div className="absolute -right-12 -top-12 h-40 w-40 rounded-full bg-primary/5 blur-3xl" />
            <div className="absolute -bottom-8 -left-8 h-32 w-32 rounded-full bg-success/5 blur-3xl" />

            <div className="relative">
              <div className="flex flex-col items-center gap-6 sm:flex-row">
                {/* Big score */}
                <div className="flex flex-col items-center">
                  <div className="flex items-baseline gap-1">
                    <span className="text-6xl font-extrabold tracking-tight text-primary">
                      {Number(animatedScore.toFixed(2))}
                    </span>
                    <span className="text-2xl font-semibold text-text-secondary ml-1">
                      điểm
                    </span>
                  </div>
                  <p className="mt-1 flex items-center gap-1.5 text-sm text-text-secondary">
                    <Clock className="h-3.5 w-3.5" />
                    {result.timeMinutes} phút
                    <span className="mx-1 text-border">•</span>
                    {animatedCorrect}/{result.totalQuestions} câu đúng
                  </p>
                </div>

                <div className="hidden h-20 w-px bg-border sm:block" />

                {/* Stats */}
                <div className="flex flex-wrap items-center gap-3">
                  <div className="flex items-center gap-2 rounded-lg bg-success/10 px-3 py-2">
                    <CheckCircle2 className="h-4 w-4 text-success" />
                    <div>
                      <p className="text-lg font-bold text-success">{result.correct}</p>
                      <p className="text-xs text-success/70">Đúng</p>
                    </div>
                  </div>
                  <div className="flex items-center gap-2 rounded-lg bg-danger/10 px-3 py-2">
                    <XCircle className="h-4 w-4 text-danger" />
                    <div>
                      <p className="text-lg font-bold text-danger">{result.wrong}</p>
                      <p className="text-xs text-danger/70">Sai</p>
                    </div>
                  </div>
                  <div className="flex items-center gap-2 rounded-lg bg-gray-100 px-3 py-2">
                    <MinusCircle className="h-4 w-4 text-text-secondary" />
                    <div>
                      <p className="text-lg font-bold text-text-secondary">{result.skipped}</p>
                      <p className="text-xs text-text-secondary/70">Bỏ qua</p>
                    </div>
                  </div>
                </div>
              </div>

              {/* Rating bar */}
              <div className="mt-6 rounded-xl bg-gray-50 p-4">
                <div className="mb-2 flex items-center justify-between">
                  <span className="flex items-center gap-1.5 text-sm font-semibold text-text-primary">
                    <TrendingUp className="h-4 w-4 text-text-secondary" />
                    Năng lực: {result.subjectName}
                  </span>
                  <Badge variant={result.ratingPercent >= 70 ? 'success' : result.ratingPercent >= 50 ? 'warning' : 'danger'}>
                    {result.rating}
                  </Badge>
                </div>
                <div className="h-3 w-full overflow-hidden rounded-full bg-gray-200">
                  <div
                    className="h-full rounded-full transition-all duration-[1500ms] ease-out"
                    style={{
                      width: barsVisible ? `${result.ratingPercent}%` : '0%',
                      background: 'linear-gradient(90deg, #DC2626 0%, #F59E0B 40%, #22C55E 100%)',
                    }}
                  />
                </div>
                <div className="mt-1 flex justify-between text-xs text-text-secondary">
                  <span>Yếu</span>
                  <span>Trung bình</span>
                  <span>Tốt</span>
                </div>
              </div>
            </div>
          </Card>

          {/* Section 2 — Phân tích theo kỹ năng, nhóm theo độ khó */}
          <Card padding="lg">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="text-lg font-bold tracking-tight text-text-primary">
                Phân tích kỹ năng chi tiết
              </h2>
              <span className="text-xs text-text-secondary">
                {result.skills.length} kỹ năng
              </span>
            </div>

            {(['Cơ bản', 'Trung bình', 'Nâng cao'] as const).map((diff) => {
              const skills = groupedSkills[diff];
              if (!skills || skills.length === 0) return null;
              return (
                <div key={diff} className="mb-6 last:mb-0">
                  <div className="mb-3 flex items-center gap-2">
                    <Tag label={diff} color={difficultyColor[diff]} />
                    <div className="flex-1 border-t border-border" />
                  </div>
                  <div className="space-y-3">
                    {skills
                      .sort((a, b) => a.percent - b.percent)
                      .map((skill) => (
                        <div
                          key={skill.name}
                          className="rounded-xl border border-border p-3.5 transition-all duration-200 hover:bg-gray-50/50"
                        >
                          <div className="mb-2 flex items-center justify-between">
                            <div className="flex items-center gap-2">
                              <span className="text-sm font-semibold text-text-primary">
                                {skill.name}
                              </span>
                              <Badge variant={levelVariant[skill.level]}>{skill.level}</Badge>
                            </div>
                            <span className="text-sm font-bold text-text-primary">
                              {skill.score}/{skill.total}
                            </span>
                          </div>
                          <div className="h-2 w-full overflow-hidden rounded-full bg-gray-100">
                            <div
                              className={`h-full rounded-full ${levelColor[skill.level]} transition-all duration-[1200ms] ease-out`}
                              style={{ width: barsVisible ? `${skill.percent}%` : '0%' }}
                            />
                          </div>
                          <div className="mt-1.5 flex items-center justify-between text-xs text-text-secondary">
                            <span>{skill.percent}%</span>
                            {skill.level === 'Yếu' && (
                              <span className="flex items-center gap-1 text-danger">
                                <Sparkles className="h-3 w-3" /> Ưu tiên ôn tập
                              </span>
                            )}
                          </div>
                        </div>
                      ))}
                  </div>
                </div>
              );
            })}
          </Card>

          {/* Tóm tắt mạnh / yếu */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <Card padding="md" className="border-success/20 bg-success/5">
              <h3 className="flex items-center gap-1.5 text-sm font-semibold text-success mb-2">
                <CheckCircle2 className="h-4 w-4" /> Điểm mạnh
              </h3>
              <ul className="space-y-1">
                {result.strengths.map((s) => (
                  <li key={s} className="text-sm text-text-secondary flex items-start gap-1.5">
                    <span className="mt-1.5 h-1.5 w-1.5 flex-shrink-0 rounded-full bg-success" />
                    {s}
                  </li>
                ))}
              </ul>
            </Card>
            <Card padding="md" className="border-danger/20 bg-danger/5">
              <h3 className="flex items-center gap-1.5 text-sm font-semibold text-danger mb-2">
                <XCircle className="h-4 w-4" /> Cần cải thiện
              </h3>
              <ul className="space-y-1">
                {result.weaknesses.map((s) => (
                  <li key={s} className="text-sm text-text-secondary flex items-start gap-1.5">
                    <span className="mt-1.5 h-1.5 w-1.5 flex-shrink-0 rounded-full bg-danger" />
                    {s}
                  </li>
                ))}
              </ul>
            </Card>
          </div>
        </div>

        {/* ====== CỘT PHẢI (40%) ====== */}
        <div className="space-y-6 lg:col-span-2">
          {/* Radar Chart */}
          <Card padding="lg">
            <h2 className="mb-1 text-lg font-bold tracking-tight text-text-primary">
              Bản đồ năng lực
            </h2>
            <p className="mb-4 text-xs text-text-secondary">{result.subjectName}</p>

            <div className="h-[340px] w-full">
              <ResponsiveContainer width="100%" height="100%">
                <RadarChart cx="50%" cy="50%" outerRadius="65%" data={radarData}>
                  <PolarGrid stroke="#E5E7EB" strokeDasharray="3 3" />
                  <PolarAngleAxis
                    dataKey="subject"
                    tick={{ fontSize: 10, fill: '#6B7280' }}
                    tickLine={false}
                  />
                  <PolarRadiusAxis
                    angle={90}
                    domain={[0, 100]}
                    tick={{ fontSize: 9, fill: '#9CA3AF' }}
                    tickCount={5}
                    axisLine={false}
                  />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: '#fff',
                      border: '1px solid #E5E7EB',
                      borderRadius: '12px',
                      fontSize: '13px',
                      boxShadow: '0 4px 12px rgba(0,0,0,0.08)',
                    }}
                    formatter={(value) => [`${value}%`, 'Điểm']}
                    labelFormatter={(_, payload) => {
                      const item = payload?.[0]?.payload;
                      return item?.fullName || '';
                    }}
                  />
                  <Radar
                    name="Năng lực"
                    dataKey="score"
                    stroke="#C8102E"
                    strokeWidth={2}
                    fill="#C8102E"
                    fillOpacity={0.15}
                    animationDuration={1500}
                    animationEasing="ease-out"
                  />
                </RadarChart>
              </ResponsiveContainer>
            </div>

            <div className="mt-2 flex flex-wrap justify-center gap-4 text-xs text-text-secondary">
              <span className="flex items-center gap-1.5">
                <span className="h-2.5 w-2.5 rounded-full bg-success" /> Tốt (≥ 70%)
              </span>
              <span className="flex items-center gap-1.5">
                <span className="h-2.5 w-2.5 rounded-full bg-warning" /> TB (50-69%)
              </span>
              <span className="flex items-center gap-1.5">
                <span className="h-2.5 w-2.5 rounded-full bg-danger" /> Yếu (&lt; 50%)
              </span>
            </div>
          </Card>

          {/* AI Comment */}
          <Card padding="md" className="bg-primary/5 border-primary/10">
            <div className="flex items-start gap-3">
              <Sparkles className="h-5 w-5 text-primary mt-0.5 flex-shrink-0" />
              <div>
                <h3 className="text-sm font-semibold text-text-primary mb-1">Nhận xét AI</h3>
                <p className="text-sm text-text-secondary leading-relaxed">
                  {result.aiComment}
                </p>
              </div>
            </div>
          </Card>

          {/* CTA Buttons */}
          <div className="space-y-3">
            <Button
              variant="primary"
              size="lg"
              fullWidth
              icon={<ArrowRight className="h-5 w-5" />}
              onClick={() => navigate(`/study-plan/${result.subjectId}`)}
              className="shadow-md hover:shadow-lg"
            >
              🚀 Xem lộ trình ôn tập đề xuất
            </Button>
            <Button
              variant="outline"
              size="lg"
              fullWidth
              icon={<Download className="h-5 w-5" />}
              onClick={() => alert('Tính năng tải PDF đang được phát triển!')}
            >
              📥 Tải báo cáo chi tiết (PDF)
            </Button>
            <Button
              variant="ghost"
              size="md"
              fullWidth
              icon={<RotateCcw className="h-4 w-4" />}
              onClick={() => navigate(`/quiz/${result.subjectId}`)}
            >
              Làm lại bài đánh giá
            </Button>
          </div>
        </div>
      </div>
    </div>
  );
}
