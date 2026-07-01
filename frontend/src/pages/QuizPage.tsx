import { useState, useEffect, useCallback } from 'react';
import { useParams, useNavigate, useSearchParams } from 'react-router-dom';
import { Badge, Button, ProgressBar } from '../components/ui';
import { getSubjectById } from '../data/quizData';
import type { Question } from '../data/quizData';
import { FRONTEND_TO_BACKEND_SUBJECT } from '../data/bktTopics';
import { fetchAssessment, submitAssessment, saveAssessmentResult, fetchExamQuestions, submitExam } from '../api/assessment';
import type { AssessmentQuestion } from '../api/assessment';
import {
  Clock,
  ChevronLeft,
  ChevronRight,
  Send,
  Flag,
  CheckCircle2,
  ArrowLeft,
  Loader2,
} from 'lucide-react';

// ============================================================
// Helper: chuyển câu hỏi backend (options dạng {A,B,C,D}) sang
// shape Question{options: [{label,text}]} mà UI hiện tại đang render.
// ============================================================
function adaptBackendQuestion(q: AssessmentQuestion): Question {
  return {
    id: q.id,
    content: q.question,
    options: Object.entries(q.options).map(([label, text]) => ({ label, text })),
  };
}

// ============================================================
// Helper: format thời gian
// ============================================================
function formatTime(seconds: number): string {
  const m = Math.floor(seconds / 60);
  const s = seconds % 60;
  return `${m.toString().padStart(2, '0')}:${s.toString().padStart(2, '0')}`;
}

// ============================================================
// Component chính
// ============================================================
export default function QuizPage() {
  const { subjectId } = useParams<{ subjectId: string }>(); // : Lấy các tham số động từ đường dẫn URL (Path Parameters) được định nghĩa trong Router.
  const navigate = useNavigate();
  const [searchParams] = useSearchParams(); // : Lấy tham số động từ đường dẫn URL (Query Parameters).
  const examId = searchParams.get('examId');
  const subject = getSubjectById(subjectId || '');
  const backendSubject = subjectId ? FRONTEND_TO_BACKEND_SUBJECT[subjectId] : undefined;

  const [currentQuestion, setCurrentQuestion] = useState(0);
  const [answers, setAnswers] = useState<Record<number, string>>({});
  const [flagged, setFlagged] = useState<Set<number>>(new Set());
  const [timeLeft, setTimeLeft] = useState(0);
  const [totalDuration, setTotalDuration] = useState(0); // Lưu trữ thời gian giới hạn ban đầu của bài kiểm tra (giây)
  const [showSubmitModal, setShowSubmitModal] = useState(false);

  // Câu hỏi luôn lấy từ ngân hàng đề thật qua backend (5/5 môn)
  const [remoteQuestions, setRemoteQuestions] = useState<Question[] | null>(null);
  const [loadingQuestions, setLoadingQuestions] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  // Set timer khi subject load
  useEffect(() => {
    if (subject) {
      setTimeLeft(subject.duration * 60);
      setTotalDuration(subject.duration * 60);
    }
  }, [subject]);

  // Tải câu hỏi thật từ database (hoặc ai-service cho đánh giá chung)
  useEffect(() => {
    let cancelled = false;
    setLoadingQuestions(true);
    setLoadError(null);

    const loadQuestionsPromise = examId
      ? fetchExamQuestions(examId) // Lấy đề thi từ Database nếu có examId
      : backendSubject
        ? fetchAssessment(backendSubject) // Lấy đề đánh giá năng lực từ ai-service nếu ko có examId 
        : null;

    if (!loadQuestionsPromise) {
      setLoadingQuestions(false);
      return;
    }

    loadQuestionsPromise
      .then((res) => {
        if (cancelled) return;
        setRemoteQuestions(res.questions.map(adaptBackendQuestion)); // Chuyển đổi câu hỏi từ backend sang format Question
        if (res.duration) {
          setTimeLeft(res.duration * 60);
          setTotalDuration(res.duration * 60); // Cập nhật lại thời gian theo cấu hình thực tế của kỳ thi trong database
        }
      })
      .catch((err: Error) => {
        if (!cancelled) setLoadError(err.message);
      })
      .finally(() => {
        if (!cancelled) setLoadingQuestions(false);
      });

    return () => { cancelled = true; };
  }, [backendSubject, examId]);

  // Đồng hồ đếm ngược
  useEffect(() => {
    if (timeLeft <= 0) return;
    const timer = setInterval(() => setTimeLeft((t) => Math.max(0, t - 1)), 1000);
    return () => clearInterval(timer);
  }, [timeLeft]);

  // Chọn đáp án
  const selectAnswer = useCallback(
    (label: string) => {
      setAnswers((prev) => ({ ...prev, [currentQuestion]: label }));
    },
    [currentQuestion],
  );

  // Toggle đánh dấu
  const toggleFlag = useCallback(() => {
    setFlagged((prev) => {
      const next = new Set(prev);
      if (next.has(currentQuestion)) next.delete(currentQuestion);
      else next.add(currentQuestion);
      return next;
    });
  }, [currentQuestion]);

  // ── Guard: môn không tồn tại ──
  if (!subject) {
    return (
      <div className="mx-auto flex max-w-lg flex-col items-center justify-center py-20 text-center">
        <span className="text-5xl mb-4">🔍</span>
        <h2 className="text-xl font-bold text-text-primary mb-2">Không tìm thấy môn học</h2>
        <p className="text-sm text-text-secondary mb-6">
          Môn học bạn yêu cầu không tồn tại hoặc đã bị xóa.
        </p>
        <Button variant="primary" onClick={() => navigate('/quiz')}>
          <ArrowLeft className="h-4 w-4" />
          Quay lại danh sách
        </Button>
      </div>
    );
  }

  // ── Guard: môn chưa có trong ngân hàng đề (lỗi cấu hình) ──
  if (!backendSubject && !examId) {
    return (
      <div className="mx-auto flex max-w-lg flex-col items-center justify-center py-20 text-center">
        <span className="text-5xl mb-4">⚠️</span>
        <h2 className="text-xl font-bold text-text-primary mb-2">Môn học chưa có đề đánh giá</h2>
        <p className="text-sm text-text-secondary mb-6">
          Môn này chưa được cấu hình trong ngân hàng câu hỏi.
        </p>
        <Button variant="primary" onClick={() => navigate('/quiz')}>
          <ArrowLeft className="h-4 w-4" />
          Quay lại danh sách
        </Button>
      </div>
    );
  }

  // ── Guard: đang tải câu hỏi từ backend ──
  if (loadingQuestions) {
    return (
      <div className="mx-auto flex max-w-lg flex-col items-center justify-center py-20 text-center">
        <Loader2 className="h-8 w-8 animate-spin text-primary mb-4" />
        <h2 className="text-lg font-semibold text-text-primary">Đang tải đề đánh giá...</h2>
        <p className="text-sm text-text-secondary mt-1">{subject.name}</p>
      </div>
    );
  }

  // ── Guard: tải câu hỏi lỗi ──
  if (loadError) {
    return (
      <div className="mx-auto flex max-w-lg flex-col items-center justify-center py-20 text-center">
        <span className="text-5xl mb-4">⚠️</span>
        <h2 className="text-xl font-bold text-text-primary mb-2">Không tải được đề</h2>
        <p className="text-sm text-text-secondary mb-6">{loadError}</p>
        <Button variant="primary" onClick={() => navigate('/quiz')}>
          <ArrowLeft className="h-4 w-4" />
          Quay lại danh sách
        </Button>
      </div>
    );
  }

  const questions = remoteQuestions ?? [];
  const totalQuestions = questions.length;

  // Nộp bài: chấm điểm qua ngân hàng đề + cập nhật BKT thật rồi mới chuyển trang
  async function handleSubmit() {
    setShowSubmitModal(false);
    setSubmitting(true);
    try {
      const payload = questions
        .map((q: Question, idx: number) => ({ question_id: String(q.id), selected: answers[idx] }))
        .filter((a: { question_id: string; selected: string | undefined }): a is { question_id: string; selected: string } => Boolean(a.selected));

      // Tính toán thời gian làm bài thực tế (ms)
      const durationMs = (totalDuration - timeLeft) * 1000;

      const submitResponse = examId
        ? await submitExam(examId, payload, durationMs)
        : await submitAssessment(backendSubject!, payload);

      const elapsedMinutes = Math.max(1, Math.round((totalDuration - timeLeft) / 60));

      saveAssessmentResult(subject!.id, {
        submitResponse,
        totalQuestionsAssigned: totalQuestions,
        timeMinutes: elapsedMinutes,
      });

      navigate(`/result/${subject!.id}`);
    } catch (err) {
      alert(err instanceof Error ? err.message : 'Không thể nộp bài, vui lòng thử lại.');
    } finally {
      setSubmitting(false);
    }
  }
  const question = questions[currentQuestion];
  const progress = ((currentQuestion + 1) / totalQuestions) * 100;
  const isLowTime = timeLeft < 5 * 60;
  const answeredCount = Object.keys(answers).length;

  const goTo = (index: number) => {
    if (index >= 0 && index < totalQuestions) setCurrentQuestion(index);
  };

  // Badge variant cho subject
  const badgeVariant = (
    subject.color === 'info' ? 'info' :
      subject.color === 'success' ? 'success' :
        subject.color === 'danger' ? 'danger' :
          subject.color === 'warning' ? 'warning' : 'info'
  ) as 'info' | 'success' | 'danger' | 'warning';

  // Grid column count — responsive theo số câu hỏi
  const gridCols = totalQuestions <= 6 ? 'grid-cols-6' : totalQuestions <= 10 ? 'grid-cols-10' : 'grid-cols-10';

  return (
    <div className="mx-auto max-w-3xl pb-8">
      {/* ============================================================ */}
      {/* STICKY QUIZ HEADER                                           */}
      {/* ============================================================ */}
      <div className="sticky top-0 z-20 -mx-6 -mt-6 mb-6 border-b border-border bg-surface/95 px-6 py-4 shadow-sm backdrop-blur-sm">
        <div className="flex flex-wrap items-center gap-4">
          {/* Back button */}
          <button
            onClick={() => {
              if (answeredCount > 0) {
                if (confirm('Bạn có chắc muốn thoát? Tiến trình làm bài sẽ bị mất.')) navigate('/quiz');
              } else {
                navigate('/quiz');
              }
            }}
            className="flex h-8 w-8 items-center justify-center rounded-lg text-text-secondary transition-colors hover:bg-gray-100 hover:text-text-primary"
            title="Quay lại danh sách"
          >
            <ArrowLeft className="h-4 w-4" />
          </button>

          {/* Progress */}
          <div className="min-w-0 flex-1">
            <div className="mb-1.5 flex items-center justify-between">
              <span className="text-sm font-semibold text-text-primary">
                Câu {currentQuestion + 1}{' '}
                <span className="font-normal text-text-secondary">/ {totalQuestions}</span>
              </span>
              <Badge variant={badgeVariant}>
                {subject.icon} {subject.name}
              </Badge>
            </div>
            <ProgressBar value={progress} size="sm" />
          </div>

          {/* Timer */}
          <div
            className={`flex items-center gap-2 rounded-lg border px-3 py-2 text-sm font-semibold tabular-nums ${isLowTime
              ? 'animate-pulse border-warning/30 bg-warning/10 text-warning'
              : 'border-border bg-gray-50 text-text-primary'
              }`}
          >
            <Clock className="h-4 w-4" />
            {formatTime(timeLeft)}
          </div>

          {/* Submit early */}
          <Button
            variant="outline"
            size="sm"
            icon={<Send className="h-3.5 w-3.5" />}
            onClick={() => setShowSubmitModal(true)}
          >
            Nộp bài
          </Button>
        </div>
      </div>

      {/* ============================================================ */}
      {/* QUESTION AREA                                                */}
      {/* ============================================================ */}
      <div className="rounded-2xl border border-border bg-surface p-6 shadow-sm">
        {/* Question number + flag */}
        <div className="mb-4 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-primary text-sm font-bold text-white shadow-sm">
              Q.{currentQuestion + 1}
            </span>
            <Badge variant={badgeVariant}>
              {subject.name}
            </Badge>
          </div>
          <button
            onClick={toggleFlag}
            className={`flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition-all ${flagged.has(currentQuestion)
              ? 'bg-warning/10 text-warning'
              : 'text-text-secondary hover:bg-gray-100'
              }`}
            title="Đánh dấu xem lại"
          >
            <Flag className={`h-3.5 w-3.5 ${flagged.has(currentQuestion) ? 'fill-warning' : ''}`} />
            {flagged.has(currentQuestion) ? 'Đã đánh dấu' : 'Đánh dấu'}
          </button>
        </div>

        {/* Question content */}
        <p className="mb-5 text-lg leading-relaxed text-text-primary">
          {question.content}
        </p>

        {/* Code block (nếu có) */}
        {question.code && (
          <pre className="mb-6 overflow-x-auto rounded-xl border border-[#2D2D3F] bg-[#1E1E2E] p-4 text-sm leading-relaxed text-green-400 shadow-inner">
            <code>{question.code}</code>
          </pre>
        )}

        {/* Answer options */}
        <div className="space-y-3">
          {question.options.map((opt) => {
            const isSelected = answers[currentQuestion] === opt.label;
            return (
              <button
                key={opt.label}
                onClick={() => selectAnswer(opt.label)}
                className={`group flex w-full items-center gap-4 rounded-xl border-2 p-4 text-left transition-all duration-150 ${isSelected
                  ? 'border-primary bg-[#FFF5F5] shadow-sm'
                  : 'border-border bg-surface hover:border-primary/40 hover:bg-primary-light'
                  }`}
              >
                {/* Label circle */}
                <span
                  className={`flex h-9 w-9 flex-shrink-0 items-center justify-center rounded-full text-sm font-bold transition-all ${isSelected
                    ? 'bg-primary text-white shadow-sm'
                    : 'bg-gray-100 text-text-secondary group-hover:bg-primary/10 group-hover:text-primary'
                    }`}
                >
                  {opt.label}
                </span>

                {/* Text */}
                <span
                  className={`flex-1 text-sm leading-relaxed ${isSelected ? 'font-medium text-text-primary' : 'text-text-secondary group-hover:text-text-primary'
                    }`}
                >
                  {opt.text}
                </span>

                {/* Check icon */}
                {isSelected && (
                  <CheckCircle2 className="h-5 w-5 flex-shrink-0 text-primary" />
                )}
              </button>
            );
          })}
        </div>
      </div>

      {/* ============================================================ */}
      {/* NAVIGATION                                                   */}
      {/* ============================================================ */}
      <div className="mt-6 flex items-center justify-between">
        <Button
          variant="ghost"
          size="lg"
          icon={<ChevronLeft className="h-5 w-5" />}
          onClick={() => goTo(currentQuestion - 1)}
          disabled={currentQuestion === 0}
        >
          Câu trước
        </Button>

        <span className="text-sm text-text-secondary">
          Đã trả lời {answeredCount}/{totalQuestions}
        </span>

        {currentQuestion === totalQuestions - 1 ? (
          <Button
            variant="primary"
            size="lg"
            icon={<Send className="h-4.5 w-4.5" />}
            onClick={() => setShowSubmitModal(true)}
          >
            Nộp bài
          </Button>
        ) : (
          <Button
            variant="primary"
            size="lg"
            onClick={() => goTo(currentQuestion + 1)}
          >
            Câu tiếp theo
            <ChevronRight className="h-5 w-5" />
          </Button>
        )}
      </div>

      {/* ============================================================ */}
      {/* QUESTION GRID                                                */}
      {/* ============================================================ */}
      <div className="mt-8 rounded-2xl border border-border bg-surface p-5 shadow-sm">
        <div className="mb-3 flex items-center justify-between">
          <h3 className="text-sm font-semibold text-text-primary">Bảng câu hỏi</h3>
          <div className="flex flex-wrap items-center gap-4 text-xs text-text-secondary">
            <span className="flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-sm bg-gray-200" /> Chưa trả lời
            </span>
            <span className="flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-sm bg-success" /> Đã trả lời
            </span>
            <span className="flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-sm border-2 border-primary" /> Hiện tại
            </span>
            <span className="flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-sm bg-warning" /> Xem lại
            </span>
          </div>
        </div>

        <div className={`grid ${gridCols} gap-2`}>
          {questions.map((q, i) => {
            const isCurrent = i === currentQuestion;
            const isAnswered = i in answers;
            const isFlagged = flagged.has(i);

            let cellClass = 'bg-gray-100 text-text-secondary hover:bg-gray-200';
            if (isFlagged) cellClass = 'bg-warning/15 text-warning border-warning/30 border';
            if (isAnswered && !isFlagged) cellClass = 'bg-success/15 text-success';
            if (isCurrent) cellClass = 'border-2 border-primary bg-primary/5 text-primary font-bold';

            const tooltipText = `Câu ${i + 1}: ${q.content.slice(0, 60)}...`;

            return (
              <button
                key={q.id}
                onClick={() => goTo(i)}
                title={tooltipText}
                className={`flex h-10 w-full items-center justify-center rounded-lg text-xs font-medium transition-all duration-100 hover:scale-105 ${cellClass}`}
              >
                {i + 1}
              </button>
            );
          })}
        </div>
      </div>

      {/* ============================================================ */}
      {/* SUBMIT MODAL                                                 */}
      {/* ============================================================ */}
      {showSubmitModal && (
        <div className="fixed inset-0 z-[9998] flex items-center justify-center bg-black/40 backdrop-blur-sm">
          <div className="w-full max-w-md rounded-2xl border border-border bg-surface p-6 shadow-2xl">
            <div className="flex items-center gap-3 mb-4">
              <span className="text-3xl">{subject.icon}</span>
              <div>
                <h2 className="text-xl font-bold text-text-primary">Xác nhận nộp bài</h2>
                <p className="text-sm text-text-secondary">{subject.name}</p>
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
                ⚠️ Bạn còn <strong>{totalQuestions - answeredCount}</strong> câu chưa trả lời. Bạn có chắc muốn nộp bài?
              </p>
            )}

            <div className="flex items-center justify-end gap-3">
              <Button variant="ghost" onClick={() => setShowSubmitModal(false)}>
                Tiếp tục làm bài
              </Button>
              <Button
                variant="primary"
                icon={submitting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
                disabled={submitting}
                onClick={handleSubmit}
              >
                {submitting ? 'Đang nộp bài...' : 'Nộp bài ngay'}
              </Button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
