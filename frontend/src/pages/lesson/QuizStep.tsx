import { useState, useEffect, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { Card, Button, Badge } from '../../components/ui';
import type { QuizQuestion } from '../../data/lessonData';
import { submitBktResponses } from '../../api/assessment';
import type { SkillMastery } from '../../api/assessment';
import { CheckCircle2, XCircle, RotateCcw, ArrowRight, Loader2, TrendingUp } from 'lucide-react';

interface Props {
  questions: QuizQuestion[];
  topicId: string;
}

// ── Confetti CSS (keyframes injected via style tag) ──
const confettiCSS = `
@keyframes confetti-fall {
  0% { transform: translateY(-100vh) rotate(0deg); opacity: 1; }
  100% { transform: translateY(100vh) rotate(720deg); opacity: 0; }
}
@keyframes confetti-shake {
  0%, 100% { transform: translateX(0); }
  25% { transform: translateX(15px); }
  75% { transform: translateX(-15px); }
}
.confetti-piece {
  position: fixed;
  top: 0;
  animation: confetti-fall 3s ease-out forwards, confetti-shake 0.5s ease-in-out infinite;
  z-index: 100;
  pointer-events: none;
}`;

function ConfettiEffect() {
  const colors = ['#C8102E', '#22C55E', '#F59E0B', '#3B82F6', '#8B5CF6', '#EC4899'];
  const pieces = Array.from({ length: 40 }, (_, i) => ({
    id: i,
    left: `${Math.random() * 100}%`,
    delay: `${Math.random() * 2}s`,
    size: Math.random() * 8 + 4,
    color: colors[i % colors.length],
    shape: i % 3 === 0 ? 'circle' : 'rect',
  }));

  return (
    <>
      <style>{confettiCSS}</style>
      {pieces.map((p) => (
        <div
          key={p.id}
          className="confetti-piece"
          style={{
            left: p.left,
            animationDelay: p.delay,
            width: p.size,
            height: p.shape === 'circle' ? p.size : p.size * 2,
            borderRadius: p.shape === 'circle' ? '50%' : '2px',
            backgroundColor: p.color,
          }}
        />
      ))}
    </>
  );
}

export default function QuizStep({ questions, topicId }: Props) {
  const navigate = useNavigate();
  const [currentQ, setCurrentQ] = useState(0);
  const [selected, setSelected] = useState<string | null>(null);
  const [checked, setChecked] = useState(false);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [finished, setFinished] = useState(false);

  // Cập nhật mastery BKT cho topicId ngay khi làm xong quiz (gắn skill_id = topicId
  // vì cả bài học chỉ xoay quanh đúng 1 topic BKT) — đóng vòng lặp BKT/FSRS.
  const [submittingMastery, setSubmittingMastery] = useState(false);
  const [updatedMastery, setUpdatedMastery] = useState<SkillMastery | null>(null);
  const submittedRef = useRef(false);

  const q = questions[currentQ];
  const isCorrect = checked && selected === q?.correctAnswer;
  const isWrong = checked && selected !== q?.correctAnswer;
  const total = questions.length;
  const correctCount = Object.entries(answers).filter(
    ([qId, ans]) => questions.find((qq) => qq.id === qId)?.correctAnswer === ans
  ).length;

  function handleCheck() {
    if (!selected || !q) return;
    setAnswers((prev) => ({ ...prev, [q.id]: selected }));
    setChecked(true);
  }

  function handleNext() {
    if (currentQ + 1 >= total) {
      setFinished(true);
    } else {
      setCurrentQ((i) => i + 1);
      setSelected(null);
      setChecked(false);
    }
  }

  useEffect(() => {
    if (!finished || submittedRef.current) return;
    submittedRef.current = true;

    const responses = Object.entries(answers).map(([questionId, selectedLabel]) => ({
      skill_id: topicId,
      question_id: questionId,
      is_correct: questions.find((qq) => qq.id === questionId)?.correctAnswer === selectedLabel,
    }));
    if (responses.length === 0) return;

    setSubmittingMastery(true);
    submitBktResponses(responses)
      .then((res) => {
        // updated_skills có 1 phần tử cho MỖI response (không gộp theo skill_id),
        // theo đúng thứ tự xử lý — lấy phần tử cuối cùng để có P(L) sau cùng,
        // không phải sau câu đầu tiên.
        const skills = res.updated_skills.filter((s) => s.skill_id === topicId);
        const skill = skills[skills.length - 1];
        if (skill) setUpdatedMastery(skill);
      })
      .catch(() => { /* cập nhật ngầm — không chặn UX nếu lỗi */ })
      .finally(() => setSubmittingMastery(false));
  }, [finished, answers, questions, topicId]);

  // ── Finished screen ──
  if (finished) {
    const pct = Math.round((correctCount / total) * 100);
    return (
      <div className="mx-auto max-w-lg text-center py-10 relative">
        {pct >= 60 && <ConfettiEffect />}
        <span className="text-6xl block mb-3">🏆</span>
        <h2 className="text-2xl font-bold text-text-primary mb-2">Hoàn thành chủ đề!</h2>
        <p className="text-sm text-text-secondary mb-6">
          Bạn trả lời đúng <span className="font-bold text-primary">{correctCount}/{total}</span> câu ({pct}%)
        </p>

        <Card padding="md" className="mb-6">
          <div className="flex items-center justify-center gap-6">
            <div className="text-center">
              <p className="text-3xl font-extrabold text-success">{correctCount}</p>
              <p className="text-xs text-text-secondary">Đúng</p>
            </div>
            <div className="h-10 w-px bg-border" />
            <div className="text-center">
              <p className="text-3xl font-extrabold text-danger">{total - correctCount}</p>
              <p className="text-xs text-text-secondary">Sai</p>
            </div>
            <div className="h-10 w-px bg-border" />
            <div className="text-center">
              <p className="text-3xl font-extrabold text-primary">{pct}%</p>
              <p className="text-xs text-text-secondary">Điểm</p>
            </div>
          </div>
        </Card>

        {/* Mastery BKT cập nhật sau quiz này */}
        {submittingMastery ? (
          <div className="mb-6 flex items-center justify-center gap-2 text-sm text-text-secondary">
            <Loader2 className="h-4 w-4 animate-spin" /> Đang cập nhật mức thành thạo...
          </div>
        ) : updatedMastery ? (
          <Card padding="md" className="mb-6 border-primary/20 bg-primary/5">
            <div className="flex items-center justify-center gap-2 text-sm">
              <TrendingUp className="h-4 w-4 text-primary" />
              <span className="text-text-secondary">Mức thành thạo chủ đề này:</span>
              <span className="font-bold text-primary">{Math.round(updatedMastery.p_mastery * 100)}%</span>
              <Badge variant={updatedMastery.level === 'Yếu' ? 'danger' : updatedMastery.level === 'Trung bình' ? 'warning' : 'success'}>
                {updatedMastery.level}
              </Badge>
            </div>
          </Card>
        ) : null}

        <div className="flex gap-3 justify-center">
          <Button variant="outline" size="md" onClick={() => navigate(`/lesson/${topicId}`)} icon={<RotateCcw className="h-4 w-4" />}>
            Xem lại bài học
          </Button>
          <Button size="md" onClick={() => navigate('/study-plan')} icon={<ArrowRight className="h-4 w-4" />}>
            Sang chủ đề tiếp theo →
          </Button>
        </div>
      </div>
    );
  }

  if (!q) return null;

  return (
    <div className="mx-auto max-w-2xl">
      {/* Progress */}
      <div className="flex items-center justify-between mb-4">
        <span className="text-sm font-semibold text-text-primary">Câu {currentQ + 1} / {total}</span>
        <Badge variant="info">{correctCount} đúng</Badge>
      </div>
      <div className="h-1.5 w-full rounded-full bg-gray-100 mb-6 overflow-hidden">
        <div className="h-full rounded-full bg-secondary transition-all duration-300" style={{ width: `${((currentQ + 1) / total) * 100}%` }} />
      </div>

      {/* Question */}
      <Card padding="lg">
        <p className="text-base font-bold text-text-primary mb-4 leading-relaxed">{q.question}</p>

        {q.code && (
          <pre className="mb-4 rounded-xl bg-gray-900 p-4 overflow-x-auto">
            <code className="text-sm text-green-300 font-mono whitespace-pre">{q.code}</code>
          </pre>
        )}

        {/* Options */}
        <div className="space-y-2.5">
          {q.options.map((opt) => {
            const isThis = selected === opt.label;
            const isCorrectAns = opt.label === q.correctAnswer;
            let borderClass = 'border-border hover:border-primary/30';
            let bgClass = 'bg-white hover:bg-primary/[0.02]';
            let icon = null;

            if (checked) {
              if (isCorrectAns) {
                borderClass = 'border-success/50';
                bgClass = 'bg-success/5';
                icon = <CheckCircle2 className="h-5 w-5 text-success flex-shrink-0" />;
              } else if (isThis && !isCorrectAns) {
                borderClass = 'border-danger/50';
                bgClass = 'bg-danger/5';
                icon = <XCircle className="h-5 w-5 text-danger flex-shrink-0" />;
              }
            } else if (isThis) {
              borderClass = 'border-primary ring-2 ring-primary/20';
              bgClass = 'bg-primary/5';
            }

            return (
              <button
                key={opt.label}
                onClick={() => !checked && setSelected(opt.label)}
                disabled={checked}
                className={`w-full flex items-center gap-3 rounded-xl border-2 p-3.5 text-left transition-all duration-150 ${borderClass} ${bgClass} ${checked ? 'cursor-default' : 'cursor-pointer'}`}
              >
                <span className={`flex h-8 w-8 items-center justify-center rounded-lg text-sm font-bold flex-shrink-0 ${
                  isThis && !checked ? 'bg-primary text-white' : 'bg-gray-100 text-text-secondary'
                }`}>
                  {opt.label}
                </span>
                <span className="text-sm font-medium text-text-primary flex-1">{opt.text}</span>
                {icon}
              </button>
            );
          })}
        </div>

        {/* Feedback after check */}
        {checked && (
          <div className={`mt-4 rounded-xl p-4 ${isCorrect ? 'bg-success/5 border border-success/20' : 'bg-danger/5 border border-danger/20'}`}>
            <p className={`text-sm font-semibold mb-1 ${isCorrect ? 'text-success' : 'text-danger'}`}>
              {isCorrect ? '🎉 Chính xác!' : '❌ Chưa đúng'}
            </p>
            <p className="text-sm text-text-secondary leading-relaxed">{q.explanation}</p>
          </div>
        )}

        {/* Action buttons */}
        <div className="mt-6 flex justify-end gap-3">
          {!checked ? (
            <Button size="md" onClick={handleCheck} disabled={!selected}>
              Kiểm tra
            </Button>
          ) : (
            <Button size="md" onClick={handleNext} icon={<ArrowRight className="h-4 w-4" />}>
              {currentQ + 1 >= total ? 'Xem kết quả' : 'Câu tiếp theo'}
            </Button>
          )}
        </div>
      </Card>
    </div>
  );
}
