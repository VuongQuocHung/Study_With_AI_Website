import { useState, useEffect, useCallback, useRef } from 'react';
import { useParams, useNavigate, useSearchParams } from 'react-router-dom';
import { Button, ProgressBar } from '../components/ui';
import { fetchTopicQuizQuestions, submitTopicQuiz, TopicQuizCooldownError } from '../api/assessment';
import type { TopicQuizResponse } from '../api/assessment';
import ReactMarkdown from 'react-markdown';
import remarkMath from 'remark-math';
import rehypeKatex from 'rehype-katex';
import 'katex/dist/katex.min.css';

import {
  Clock,
  ChevronLeft,
  ChevronRight,
  Send,
  Flag,
  CheckCircle2,
  XCircle,
  ArrowLeft,
  Loader2,
  Brain,
  BarChart3,
  RotateCcw,
} from 'lucide-react';

// ── Constants ──────────────────────────────────────────────
const QUIZ_DURATION_SECONDS = 60 * 60; // 60 phút cho phiên quiz ôn tập
const QUIZ_RETRY_COOLDOWN_MINUTES = 30;

// ── Helpers ────────────────────────────────────────────────
function formatTime(seconds: number): string {
  const m = Math.floor(seconds / 60);
  const s = seconds % 60;
  return `${m.toString().padStart(2, '0')}:${s.toString().padStart(2, '0')}`;
}

function formatUnlockTime(iso: string): string {
  return new Date(iso).toLocaleTimeString('vi-VN', {
    hour: '2-digit',
    minute: '2-digit',
  });
}

function formatCooldownRemaining(untilMs: number, nowMs: number): string {
  const totalSeconds = Math.max(0, Math.ceil((untilMs - nowMs) / 1000));
  const minutes = Math.floor(totalSeconds / 60);
  const seconds = totalSeconds % 60;
  if (minutes <= 0) return `${seconds} giây`;
  return `${minutes} phút ${seconds.toString().padStart(2, '0')} giây`;
}

const MASTERY_LABEL: Record<string, string> = {
  weak: 'Yếu',
  average: 'Trung bình',
  good: 'Tốt',
  very_good: 'Khá giỏi',
  excellent: 'Xuất sắc',
};

const MASTERY_COLOR: Record<string, string> = {
  weak: 'text-danger',
  average: 'text-warning',
  good: 'text-success',
  very_good: 'text-success',
  excellent: 'text-primary',
};

const DIFFICULTY_BADGE: Record<string, { label: string; cls: string }> = {
  easy: { label: 'Dễ', cls: 'bg-success/10 text-success border-success/20' },
  medium: { label: 'Trung bình', cls: 'bg-warning/10 text-warning border-warning/20' },
  hard: { label: 'Khó', cls: 'bg-danger/10 text-danger border-danger/20' },
};

function MathText({ text }: { text: string }) {
  if (!text) return null;
  // Convert \( \) to $ $ for remark-math
  const processText = text.replace(/\\\(/g, '$').replace(/\\\)/g, '$').replace(/\\\[/g, '$$$').replace(/\\\]/g, '$$$');
  return (
    <span className="prose prose-sm max-w-none text-current [&>span]:inline">
      <ReactMarkdown
        remarkPlugins={[remarkMath]}
        rehypePlugins={[rehypeKatex]}
        components={{
          p: ({ node, ...props }) => <span {...props} />
        }}
      >
        {processText}
      </ReactMarkdown>
    </span>
  );
}

// ── Result Screen ──────────────────────────────────────────
interface ResultScreenProps {
  quiz: TopicQuizResponse;
  answers: Record<number, string>;
  timeTaken: number;
  retryAvailableAt: string | null;
  submitWarning?: string | null;
  onRetry: () => void;
  onBack: () => void;
}

function ResultScreen({ quiz, answers, timeTaken, retryAvailableAt, submitWarning, onRetry, onBack }: ResultScreenProps) {
  const [nowMs, setNowMs] = useState(Date.now());
  const questions = quiz.questions;
  const total = questions.length;
  const correctCount = questions.filter((q, i) =>
    answers[i] !== undefined && q.correct_option_ids.includes(answers[i])
  ).length;
  const score = total > 0 ? Math.round((correctCount / total) * 100) : 0;

  const byDiff = {
    easy: { correct: 0, total: 0 },
    medium: { correct: 0, total: 0 },
    hard: { correct: 0, total: 0 }
  };
  
  questions.forEach((q, i) => {
    const diff = q.difficulty as 'easy' | 'medium' | 'hard';
    if (byDiff[diff]) {
      byDiff[diff].total++;
      if (answers[i] && q.correct_option_ids.includes(answers[i])) {
        byDiff[diff].correct++;
      }
    }
  });

  const scoreColor = score >= 80 ? 'text-success' : score >= 50 ? 'text-warning' : 'text-danger';
  const scoreRing = score >= 80 ? 'border-success' : score >= 50 ? 'border-warning' : 'border-danger';
  const retryAvailableMs = retryAvailableAt ? new Date(retryAvailableAt).getTime() : NaN;
  const isRetryLocked = Number.isFinite(retryAvailableMs) && retryAvailableMs > nowMs;

  useEffect(() => {
    if (!isRetryLocked) return;
    const timer = window.setInterval(() => setNowMs(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, [isRetryLocked]);

  return (
    <div className="mx-auto max-w-2xl pb-12 animate-in fade-in duration-500">
      {/* Header */}
      <div className="mb-8 text-center">
        <div className={`mx-auto mb-4 flex h-24 w-24 items-center justify-center rounded-full border-4 ${scoreRing} bg-surface shadow-lg`}>
          <span className={`text-3xl font-black ${scoreColor}`}>{score}%</span>
        </div>
        <h1 className="text-2xl font-bold text-text-primary mb-1">Kết quả Quiz</h1>
        <p className="text-sm text-text-secondary">
          Năng lực BKT: <span className={`font-semibold ${MASTERY_COLOR[quiz.mastery_level] || 'text-text-primary'}`}>
            {MASTERY_LABEL[quiz.mastery_level] || quiz.mastery_level}
          </span>
        </p>
      </div>

      {submitWarning && (
        <div className="mb-6 rounded-xl border border-warning/20 bg-warning/5 px-4 py-3 text-sm font-medium text-warning">
          {submitWarning}
        </div>
      )}

      {/* Stats grid */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mb-6">
        {[
          { label: 'Đúng', value: correctCount, color: 'text-success', bg: 'bg-success/10' },
          { label: 'Sai', value: total - correctCount, color: 'text-danger', bg: 'bg-danger/10' },
          { label: 'Tổng câu', value: total, color: 'text-primary', bg: 'bg-primary/10' },
          { label: 'Thời gian', value: formatTime(timeTaken), color: 'text-text-primary', bg: 'bg-gray-100' },
        ].map(({ label, value, color, bg }) => (
          <div key={label} className={`rounded-xl ${bg} p-4 text-center`}>
            <p className={`text-2xl font-black ${color}`}>{value}</p>
            <p className="text-xs text-text-secondary mt-0.5">{label}</p>
          </div>
        ))}
      </div>

      {/* Distribution breakdown */}
      <div className="rounded-xl border border-border bg-surface p-4 mb-6">
        <div className="flex items-center gap-2 mb-3">
          <BarChart3 className="h-4 w-4 text-text-secondary" />
          <h3 className="text-sm font-semibold text-text-primary">Kết quả theo độ khó</h3>
        </div>
        <div className="space-y-3">
          {(['easy', 'medium', 'hard'] as const).map((diff) => {
            const d = byDiff[diff];
            if (d.total === 0) return null;
            const pct = Math.round((d.correct / d.total) * 100);
            const badge = DIFFICULTY_BADGE[diff];
            return (
              <div key={diff}>
                <div className="flex items-center justify-between mb-1">
                  <span className={`inline-flex items-center rounded-full border px-2 py-0.5 text-xs font-semibold ${badge.cls}`}>
                    {badge.label}
                  </span>
                  <span className="text-xs text-text-secondary">{d.correct}/{d.total} ({pct}%)</span>
                </div>
                <ProgressBar
                  value={pct}
                  color={pct >= 70 ? 'bg-success' : pct >= 40 ? 'bg-warning' : 'bg-danger'}
                  size="sm"
                />
              </div>
            );
          })}
        </div>
      </div>

      {/* Action buttons */}
      <div className="flex flex-col sm:flex-row gap-3 justify-center">
        <Button variant="ghost" onClick={onBack} icon={<ArrowLeft className="h-4 w-4" />}>
          Quay lại lộ trình
        </Button>
        <Button
          variant="outline"
          onClick={onRetry}
          disabled={isRetryLocked}
          icon={isRetryLocked ? <Clock className="h-4 w-4" /> : <RotateCcw className="h-4 w-4" />}
        >
          {isRetryLocked
            ? `Làm lại sau ${formatCooldownRemaining(retryAvailableMs, nowMs)}`
            : 'Làm lại'}
        </Button>
      </div>

      {/* Question review */}
      <div className="mt-8">
        <h2 className="text-base font-bold text-text-primary mb-4">Xem lại câu hỏi</h2>
        <div className="space-y-4">
          {questions.map((q, i) => {
            const selected = answers[i];
            const isCorrect = selected !== undefined && q.correct_option_ids.includes(selected);
            const correctId = q.correct_option_ids[0];
            const badge = DIFFICULTY_BADGE[q.difficulty] || DIFFICULTY_BADGE.easy;
            return (
              <div key={q.id} className={`rounded-xl border p-4 ${isCorrect ? 'border-success/30 bg-success/[0.02]' : selected ? 'border-danger/30 bg-danger/[0.02]' : 'border-border'}`}>
                <div className="flex items-start gap-2 mb-3">
                  {isCorrect
                    ? <CheckCircle2 className="h-5 w-5 flex-shrink-0 text-success mt-0.5" />
                    : selected
                      ? <XCircle className="h-5 w-5 flex-shrink-0 text-danger mt-0.5" />
                      : <span className="h-5 w-5 flex-shrink-0 mt-0.5 text-text-secondary text-xs flex items-center justify-center rounded-full border border-border">{i + 1}</span>
                  }
                  <div className="flex-1 min-w-0">
                    <div className="flex flex-wrap items-center gap-2 mb-1">
                      <span className="text-xs font-medium text-text-secondary">Câu {i + 1}</span>
                      <span className={`inline-flex items-center rounded-full border px-1.5 py-0.5 text-[10px] font-semibold ${badge.cls}`}>
                        {badge.label}
                      </span>
                    </div>
                    <div className="text-sm text-text-primary leading-relaxed">
                      <MathText text={q.question} />
                    </div>
                  </div>
                </div>

                <div className="space-y-1.5 ml-7">
                  {Object.entries(q.options).map(([label, text]) => {
                    const isOpt_correct = q.correct_option_ids.includes(label);
                    const isOpt_selected = selected === label;
                    let optCls = 'border-border text-text-secondary';
                    if (isOpt_correct) optCls = 'border-success/40 bg-success/10 text-success font-medium';
                    else if (isOpt_selected && !isOpt_correct) optCls = 'border-danger/40 bg-danger/10 text-danger';
                    return (
                      <div key={label} className={`flex items-center gap-2 rounded-lg border px-3 py-2 text-xs ${optCls}`}>
                        <span className="font-bold w-4 flex-shrink-0">{label}</span>
                        <div className="flex-1"><MathText text={text} /></div>
                        {isOpt_correct && <CheckCircle2 className="ml-auto h-3.5 w-3.5 flex-shrink-0 text-success" />}
                        {isOpt_selected && !isOpt_correct && <XCircle className="ml-auto h-3.5 w-3.5 flex-shrink-0 text-danger" />}
                      </div>
                    );
                  })}
                </div>

                {!selected && (
                  <div className="mt-2 ml-7 text-xs text-text-secondary flex gap-1">
                    <span>Đáp án đúng: <strong>{correctId}</strong> —</span>
                    <MathText text={q.options[correctId]} />
                  </div>
                )}
                {q.explanation && (
                  <div className="mt-2 ml-7 text-xs text-text-secondary bg-gray-50 rounded-lg px-3 py-2 flex gap-1">
                    <span>💡</span> <MathText text={q.explanation} />
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}

// ── Main Page ──────────────────────────────────────────────
export default function StudyQuizPage() {
  const { topicId } = useParams<{ topicId: string }>();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const sessionId = searchParams.get('session_id');

  const [quizData, setQuizData] = useState<TopicQuizResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [currentQuestion, setCurrentQuestion] = useState(0);
  const [answers, setAnswers] = useState<Record<number, string>>({});
  const [flagged, setFlagged] = useState<Set<number>>(new Set());
  const [timeLeft, setTimeLeft] = useState(QUIZ_DURATION_SECONDS);
  const [showSubmitModal, setShowSubmitModal] = useState(false);
  const [submitted, setSubmitted] = useState(false);
  const [timeTaken, setTimeTaken] = useState(0);
  const [retryAvailableAt, setRetryAvailableAt] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);

  const startTimeRef = useRef<number>(Date.now());

  function handleQuizError(err: Error) {
    if (err instanceof TopicQuizCooldownError) {
      setRetryAvailableAt(err.cooldownUntil);
    }
    setLoadError(err.message);
  }

  useEffect(() => {
    if (!topicId) return;
    let cancelled = false;
    setLoading(true);
    setLoadError(null);
    setSubmitError(null);
    setRetryAvailableAt(null);

    fetchTopicQuizQuestions(topicId)
      .then((data) => {
        if (cancelled) return;
        setQuizData(data);
        setRetryAvailableAt(null);
        startTimeRef.current = Date.now();
      })
      .catch((err: Error) => {
        if (!cancelled) handleQuizError(err);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => { cancelled = true; };
  }, [topicId]);

  useEffect(() => {
    if (submitted || submitting || loading || !quizData) return;
    if (timeLeft <= 0) {
      handleSubmitInternal();
      return;
    }
    const timer = setInterval(() => setTimeLeft((t) => Math.max(0, t - 1)), 1000);
    return () => clearInterval(timer);
  }, [timeLeft, submitted, submitting, loading]); // eslint-disable-line react-hooks/exhaustive-deps

  const selectAnswer = useCallback((label: string) => {
    setAnswers((prev) => ({ ...prev, [currentQuestion]: label }));
  }, [currentQuestion]);

  const toggleFlag = useCallback(() => {
    setFlagged((prev) => {
      const next = new Set(prev);
      if (next.has(currentQuestion)) next.delete(currentQuestion);
      else next.add(currentQuestion);
      return next;
    });
  }, [currentQuestion]);

  function handleSubmitInternal() {
    if (submitting || !quizData || !topicId) return;

    const elapsed = Math.round((Date.now() - startTimeRef.current) / 1000);
    setTimeTaken(elapsed);
    setShowSubmitModal(false);
    setSubmitting(true);
    setSubmitError(null);

    // API Submit
    if (quizData && topicId) {
      let correctCount = 0;
      const formattedAnswers = quizData.questions.map((q, i) => {
        const selected = answers[i];
        const is_correct = selected !== undefined && q.correct_option_ids.includes(selected);
        if (is_correct) correctCount++;
        return {
          question_id: q.id,
          topic_ids: q.topics || [],
          correct_option_ids: q.correct_option_ids,
          selected_option_ids: selected ? [selected] : [],
          is_correct,
          response_time_ms: 0,
        };
      });

      submitTopicQuiz(topicId, {
        courseId: 'dsa', // Fallback, would be better to fetch this from somewhere
        score: (correctCount / quizData.questions.length) * 10,
        totalQuestions: quizData.questions.length,
        correctCount,
        sessionId: sessionId || undefined,
        answers: formattedAnswers,
        startedAt: new Date(startTimeRef.current).toISOString(),
        durationMs: elapsed * 1000
      })
        .then((data) => {
          if (data?.quiz_cooldown_until) {
            setRetryAvailableAt(data.quiz_cooldown_until);
          } else {
            setRetryAvailableAt(new Date(Date.now() + QUIZ_RETRY_COOLDOWN_MINUTES * 60 * 1000).toISOString());
          }

          const bktTopic = data?.bkt_updated_topics?.find((topic: any) => topic.topic_id === topicId);
          const updatedSkill = data?.updated_skills?.find((skill: any) => skill.skill_id === topicId);
          const nextMastery = bktTopic?.mastery_level || updatedSkill?.mastery_level || updatedSkill?.level;
          if (nextMastery) {
            setQuizData((current) => current ? { ...current, mastery_level: nextMastery } : current);
          }

          if (data?.aiSync && data.aiSync.bkt === false) {
            setSubmitError('Bài đã được lưu nhưng hệ thống chưa cập nhật được năng lực BKT. Vui lòng tải lại lộ trình sau ít phút.');
          }

          setSubmitted(true);
          window.scrollTo({ top: 0, behavior: 'smooth' });
        })
        .catch((err) => {
          if (err instanceof TopicQuizCooldownError) {
            setRetryAvailableAt(err.cooldownUntil);
          }
          const message = err instanceof Error ? err.message : 'Lỗi khi lưu bài quiz';
          setSubmitError(message);
          console.error("Lỗi khi lưu bài quiz:", err);
        })
        .finally(() => {
          setSubmitting(false);
        });
    }
  }

  function handleRetry() {
    const retryAvailableMs = retryAvailableAt ? new Date(retryAvailableAt).getTime() : NaN;
    if (Number.isFinite(retryAvailableMs) && retryAvailableMs > Date.now()) return;

    setCurrentQuestion(0);
    setAnswers({});
    setFlagged(new Set());
    setTimeLeft(QUIZ_DURATION_SECONDS);
    setSubmitted(false);
    setTimeTaken(0);
    setSubmitting(false);
    setLoading(true);
    setLoadError(null);
    setSubmitError(null);
    setRetryAvailableAt(null);
    fetchTopicQuizQuestions(topicId!)
      .then((data) => {
        setQuizData(data);
        setRetryAvailableAt(null);
        startTimeRef.current = Date.now();
      })
      .catch((err: Error) => handleQuizError(err))
      .finally(() => setLoading(false));
  }

  if (loading) {
    return (
      <div className="flex flex-col items-center justify-center py-24 text-center">
        <Loader2 className="h-8 w-8 animate-spin text-primary mb-4" />
        <p className="text-sm font-semibold text-text-primary">Đang tải câu hỏi quiz...</p>
        <p className="text-xs text-text-secondary mt-1">Hệ thống đang chọn tối đa 15 câu phù hợp với năng lực của bạn</p>
      </div>
    );
  }

  if (loadError) {
    const retryAvailableMs = retryAvailableAt ? new Date(retryAvailableAt).getTime() : NaN;
    const hasRetryCooldown = Number.isFinite(retryAvailableMs) && retryAvailableMs > Date.now();

    return (
      <div className="flex flex-col items-center justify-center py-24 text-center">
        <span className="text-4xl mb-4">⚠️</span>
        <p className="text-base font-semibold text-text-primary mb-2">Không tải được câu hỏi</p>
        <p className="text-sm text-text-secondary mb-6">{loadError}</p>
        {hasRetryCooldown && retryAvailableAt && (
          <p className="mb-6 inline-flex items-center gap-1.5 rounded-full border border-warning/20 bg-warning/10 px-3 py-1 text-xs font-semibold text-warning">
            <Clock className="h-3.5 w-3.5" /> Có thể làm lại lúc {formatUnlockTime(retryAvailableAt)}
          </p>
        )}
        <Button variant="primary" onClick={() => navigate('/study-plan')} icon={<ArrowLeft className="h-4 w-4" />}>
          Quay lại lộ trình
        </Button>
      </div>
    );
  }

  if (!quizData || quizData.questions.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center py-24 text-center">
        <span className="text-4xl mb-4">📭</span>
        <p className="text-base font-semibold text-text-primary mb-2">Chưa có câu hỏi cho chủ đề này</p>
        <p className="text-sm text-text-secondary mb-6">Ngân hàng câu hỏi cho chủ đề này chưa được bổ sung.</p>
        <Button variant="primary" onClick={() => navigate('/study-plan')} icon={<ArrowLeft className="h-4 w-4" />}>
          Quay lại lộ trình
        </Button>
      </div>
    );
  }

  if (submitted) {
    return (
      <ResultScreen
        quiz={quizData}
        answers={answers}
        timeTaken={timeTaken}
        retryAvailableAt={retryAvailableAt}
        submitWarning={submitError}
        onRetry={handleRetry}
        onBack={() => navigate('/study-plan')}
      />
    );
  }

  const questions = quizData.questions;
  const totalQuestions = questions.length;
  const question = questions[currentQuestion];
  const progress = ((currentQuestion + 1) / totalQuestions) * 100;
  const isLowTime = timeLeft < 5 * 60;
  const answeredCount = Object.keys(answers).length;

  const goTo = (index: number) => {
    if (index >= 0 && index < totalQuestions) setCurrentQuestion(index);
  };

  const gridCols = totalQuestions <= 10 ? 'grid-cols-5' : 'grid-cols-10';
  const badge = DIFFICULTY_BADGE[question.difficulty] || DIFFICULTY_BADGE.easy;

  return (
    <div className="mx-auto max-w-3xl pb-8">
      {/* ── STICKY HEADER ── */}
      <div className="sticky top-0 z-20 -mx-6 -mt-6 mb-6 border-b border-border bg-surface/95 px-6 py-4 shadow-sm backdrop-blur-sm">
        <div className="flex flex-wrap items-center gap-4">
          <button
            onClick={() => {
              if (answeredCount > 0) {
                if (confirm('Bạn có chắc muốn thoát? Tiến trình làm bài sẽ bị mất.')) navigate('/study-plan');
              } else {
                navigate('/study-plan');
              }
            }}
            className="flex h-8 w-8 items-center justify-center rounded-lg text-text-secondary transition-colors hover:bg-gray-100 hover:text-text-primary"
            title="Quay lại lộ trình"
          >
            <ArrowLeft className="h-4 w-4" />
          </button>

          <div className="min-w-0 flex-1">
            <div className="mb-1.5 flex items-center justify-between">
              <span className="text-sm font-semibold text-text-primary">
                Câu {currentQuestion + 1} <span className="font-normal text-text-secondary">/ {totalQuestions}</span>
              </span>
              <div className="flex items-center gap-1.5">
                <Brain className="h-3.5 w-3.5 text-primary" />
                <span className={`text-xs font-semibold ${MASTERY_COLOR[quizData.mastery_level] || 'text-text-primary'}`}>
                  {MASTERY_LABEL[quizData.mastery_level] || quizData.mastery_level}
                </span>
              </div>
            </div>
            <ProgressBar value={progress} size="sm" />
          </div>

          <div className={`flex items-center gap-2 rounded-lg border px-3 py-2 text-sm font-semibold tabular-nums ${isLowTime
            ? 'animate-pulse border-warning/30 bg-warning/10 text-warning'
            : 'border-border bg-gray-50 text-text-primary'
            }`}>
            <Clock className="h-4 w-4" />
            {formatTime(timeLeft)}
          </div>

          <Button
            variant="outline"
            size="sm"
            icon={submitting ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Send className="h-3.5 w-3.5" />}
            onClick={() => setShowSubmitModal(true)}
            disabled={submitting}
          >
            Nộp bài
          </Button>
        </div>
      </div>

      {/* ── QUESTION AREA ── */}
      {submitError && (
        <div className="mb-4 rounded-xl border border-danger/20 bg-danger/5 px-4 py-3 text-sm font-medium text-danger">
          {submitError}
        </div>
      )}

      <div className="rounded-2xl border border-border bg-surface p-6 shadow-sm">
        <div className="mb-4 flex items-center justify-between flex-wrap gap-2">
          <div className="flex items-center gap-3">
            <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-primary text-sm font-bold text-white shadow-sm">
              Q.{currentQuestion + 1}
            </span>
            <span className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold ${badge.cls}`}>
              {badge.label}
            </span>
          </div>
          <button
            onClick={toggleFlag}
            className={`flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition-all ${flagged.has(currentQuestion)
              ? 'bg-warning/10 text-warning'
              : 'text-text-secondary hover:bg-gray-100'
              }`}
          >
            <Flag className={`h-3.5 w-3.5 ${flagged.has(currentQuestion) ? 'fill-warning' : ''}`} />
            {flagged.has(currentQuestion) ? 'Đã đánh dấu' : 'Đánh dấu'}
          </button>
        </div>

        {/* Question Text */}
        <div className="mb-6 mt-4 px-2 text-base font-medium text-text-primary leading-relaxed sm:text-lg">
          <MathText text={question.question} />
        </div>

        <div className="space-y-3">
          {Object.entries(question.options).map(([label, text]) => {
            const isSelected = answers[currentQuestion] === label;
            return (
              <button
                key={label}
                onClick={() => selectAnswer(label)}
                className={`group flex w-full items-center gap-4 rounded-xl border-2 p-4 text-left transition-all duration-150 ${isSelected
                  ? 'border-primary bg-primary/5 shadow-sm'
                  : 'border-border bg-surface hover:border-primary/40 hover:bg-primary/[0.03]'
                  }`}
              >
                <span className={`flex h-9 w-9 flex-shrink-0 items-center justify-center rounded-full text-sm font-bold transition-all ${isSelected
                  ? 'bg-primary text-white shadow-sm'
                  : 'bg-gray-100 text-text-secondary group-hover:bg-primary/10 group-hover:text-primary'
                  }`}>
                  {label}
                </span>
                <span className={`flex-1 text-sm leading-relaxed ${isSelected ? 'font-medium text-text-primary' : 'text-text-secondary group-hover:text-text-primary'}`}>
                  <MathText text={text} />
                </span>
                {isSelected && <CheckCircle2 className="h-5 w-5 flex-shrink-0 text-primary" />}
              </button>
            );
          })}
        </div>
      </div>

      {/* ── NAVIGATION ── */}
      <div className="mt-6 flex items-center justify-between">
        <Button variant="ghost" size="lg" icon={<ChevronLeft className="h-5 w-5" />} onClick={() => goTo(currentQuestion - 1)} disabled={currentQuestion === 0}>
          Câu trước
        </Button>
        <span className="text-sm text-text-secondary">Đã trả lời {answeredCount}/{totalQuestions}</span>
        {currentQuestion === totalQuestions - 1 ? (
          <Button
            variant="primary"
            size="lg"
            icon={submitting ? <Loader2 className="h-4.5 w-4.5 animate-spin" /> : <Send className="h-4.5 w-4.5" />}
            onClick={() => setShowSubmitModal(true)}
            disabled={submitting}
          >
            Nộp bài
          </Button>
        ) : (
          <Button variant="primary" size="lg" onClick={() => goTo(currentQuestion + 1)}>
            Câu tiếp theo <ChevronRight className="h-5 w-5" />
          </Button>
        )}
      </div>

      {/* ── QUESTION GRID ── */}
      <div className="mt-8 rounded-2xl border border-border bg-surface p-5 shadow-sm">
        <div className="mb-3 flex items-center justify-between">
          <h3 className="text-sm font-semibold text-text-primary">Bảng câu hỏi</h3>
          <div className="flex flex-wrap items-center gap-4 text-xs text-text-secondary">
            <span className="flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-sm bg-gray-200" /> Chưa trả lời</span>
            <span className="flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-sm bg-success" /> Đã trả lời</span>
            <span className="flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-sm border-2 border-primary" /> Hiện tại</span>
            <span className="flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-sm bg-warning" /> Xem lại</span>
          </div>
        </div>

        <div className={`grid ${gridCols} gap-2`}>
          {questions.map((q, i) => {
            const isCurrent = i === currentQuestion;
            const isAnsweredCell = i in answers;
            const isFlagged = flagged.has(i);
            const diff = q.difficulty;

            let cellClass = 'bg-gray-100 text-text-secondary hover:bg-gray-200';
            if (isFlagged) cellClass = 'bg-warning/15 text-warning border-warning/30 border';
            if (isAnsweredCell && !isFlagged) cellClass = 'bg-success/15 text-success';
            if (isCurrent) cellClass = 'border-2 border-primary bg-primary/5 text-primary font-bold';

            const diffDot = diff === 'hard' ? 'bg-danger' : diff === 'medium' ? 'bg-warning' : 'bg-success';

            return (
              <button
                key={q.id}
                onClick={() => goTo(i)}
                title={`Câu ${i + 1} (${DIFFICULTY_BADGE[diff]?.label || 'Dễ'})`}
                className={`relative flex h-10 w-full items-center justify-center rounded-lg text-xs font-medium transition-all duration-100 hover:scale-105 ${cellClass}`}
              >
                {i + 1}
                <span className={`absolute top-1 right-1 h-1.5 w-1.5 rounded-full ${diffDot} opacity-60`} />
              </button>
            );
          })}
        </div>

        {/* Difficulty legend */}
        <div className="mt-3 flex items-center gap-4 text-[10px] text-text-secondary border-t border-border pt-3">
          {(['easy', 'medium', 'hard'] as const).map((diff) => {
            const count = questions.filter(q => (q.difficulty || 'easy') === diff).length;
            if (count === 0) return null;
            return (
              <span key={diff} className="flex items-center gap-1">
                <span className={`h-1.5 w-1.5 rounded-full ${diff === 'hard' ? 'bg-danger' : diff === 'medium' ? 'bg-warning' : 'bg-success'}`} />
                {DIFFICULTY_BADGE[diff].label}: {count} câu
              </span>
            );
          })}
        </div>
      </div>

      {/* ── SUBMIT MODAL ── */}
      {showSubmitModal && (
        <div className="fixed inset-0 z-[9998] flex items-center justify-center bg-black/40 backdrop-blur-sm">
          <div className="w-full max-w-md rounded-2xl border border-border bg-surface p-6 shadow-2xl animate-in fade-in slide-in-from-bottom-4 duration-200">
            <div className="flex items-center gap-3 mb-4">
              <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-primary/10 text-primary">
                <Brain className="h-5 w-5" />
              </span>
              <div>
                <h2 className="text-xl font-bold text-text-primary">Xác nhận nộp bài</h2>
                <p className="text-sm text-text-secondary">Quiz ôn tập theo năng lực</p>
              </div>
            </div>

            <div className="rounded-xl bg-gray-50 p-4 space-y-2 mb-6">
              <div className="flex items-center justify-between text-sm">
                <span className="text-text-secondary">Đã trả lời</span>
                <span className="font-semibold text-text-primary">{answeredCount}/{totalQuestions}</span>
              </div>
              {totalQuestions - answeredCount > 0 && (
                <div className="flex items-center justify-between text-sm">
                  <span className="text-text-secondary">Chưa trả lời</span>
                  <span className="font-semibold text-warning">{totalQuestions - answeredCount}</span>
                </div>
              )}
              <div className="flex items-center justify-between text-sm">
                <span className="text-text-secondary">Thời gian còn lại</span>
                <span className={`font-semibold ${isLowTime ? 'text-warning' : 'text-text-primary'}`}>
                  {formatTime(timeLeft)}
                </span>
              </div>
              <div className="flex items-center justify-between text-sm">
                <span className="text-text-secondary">Đánh dấu xem lại</span>
                <span className="font-semibold text-text-primary">{flagged.size}</span>
              </div>
            </div>

            {totalQuestions - answeredCount > 0 && (
              <p className="text-xs text-warning mb-4 bg-warning/5 border border-warning/20 rounded-lg p-3">
                ⚠️ Bạn còn <strong>{totalQuestions - answeredCount}</strong> câu chưa trả lời.
              </p>
            )}

            <div className="flex items-center justify-end gap-3">
              <Button variant="ghost" onClick={() => setShowSubmitModal(false)}>Tiếp tục làm bài</Button>
              <Button variant="primary" icon={submitting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />} onClick={handleSubmitInternal} disabled={submitting}>Nộp bài ngay</Button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
