import { useState, useEffect } from 'react';
import { useParams, useNavigate, useSearchParams } from 'react-router-dom';
import { Tag, Button } from '../../components/ui';
import { CheckCircle2, Loader2, AlertCircle, ArrowLeft } from 'lucide-react';
import { generateStudyMaterials, saveStudyMaterials, loadStudyMaterials } from '../../api/content';
import type { StudyMaterials } from '../../api/content';
import { completeStudySessionItem } from '../../api/assessment';
import type { FsrsRating } from '../../api/assessment';
import { adaptStudyMaterials } from '../../data/lessonData';
import { TOPIC_META } from '../../data/bktTopics';
import TheoryStep from './TheoryStep';
import FlashcardStep from './FlashcardStep';

// ── Step definitions ──
const STEPS = [
  { key: 'theory', label: 'Ôn lý thuyết', icon: '📖' },
  { key: 'flashcard', label: 'Flashcard', icon: '🃏' },
] as const;

function stepFromMode(mode: string | null): number {
  return mode === 'flashcard' ? 1 : 0;
}

// ── Stepper component ──
function Stepper({ current, completed }: { current: number; completed: Set<number> }) {
  return (
    <div className="flex items-center justify-center gap-0 mb-8">
      {STEPS.map((step, idx) => {
        const isCurrent = idx === current;
        const isDone = completed.has(idx);
        const isPast = idx < current;

        return (
          <div key={step.key} className="flex items-center">
            <div className="flex flex-col items-center">
              <div
                className={`flex h-10 w-10 items-center justify-center rounded-full text-sm font-bold transition-all duration-300 ${
                  isDone
                    ? 'bg-success text-white shadow-sm shadow-success/30'
                    : isCurrent
                    ? 'bg-primary text-white shadow-sm shadow-primary/30 ring-4 ring-primary/20'
                    : 'bg-gray-100 text-text-secondary'
                }`}
              >
                {isDone ? <CheckCircle2 className="h-5 w-5" /> : <span>{step.icon}</span>}
              </div>
              <span
                className={`mt-1.5 text-xs font-medium ${
                  isCurrent ? 'text-primary' : isPast || isDone ? 'text-success' : 'text-text-secondary'
                }`}
              >
                {step.label}
              </span>
            </div>

            {idx < STEPS.length - 1 && (
              <div
                className={`h-0.5 w-16 sm:w-24 mx-2 rounded-full transition-colors duration-300 ${
                  isPast || isDone ? 'bg-success' : 'bg-gray-200'
                }`}
              />
            )}
          </div>
        );
      })}
    </div>
  );
}

// ── Main Lesson Page ──
export default function LessonPage() {
  const { topicId } = useParams<{ topicId: string }>();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const initialStep = stepFromMode(searchParams.get('mode'));
  const sessionId = searchParams.get('session_id');

  const [step, setStep] = useState(initialStep);
  const [completedSteps, setCompletedSteps] = useState<Set<number>>(new Set());

  const [materials, setMaterials] = useState<StudyMaterials | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setStep(initialStep);
    setCompletedSteps(new Set());
  }, [initialStep, topicId]);

  useEffect(() => {
    if (!topicId) return;
    let cancelled = false;
    setLoading(true);
    setError(null);

    const cached = loadStudyMaterials(topicId);
    if (cached) {
      setMaterials(cached);
      setLoading(false);
      return;
    }

    generateStudyMaterials(topicId)
      .then((res) => {
        if (cancelled) return;
        saveStudyMaterials(topicId, res);
        setMaterials(res);
      })
      .catch((err: Error) => { if (!cancelled) setError(err.message); })
      .finally(() => { if (!cancelled) setLoading(false); });

    return () => { cancelled = true; };
  }, [topicId]);

  function goToStep(nextStep: number) {
    setCompletedSteps((prev) => new Set(prev).add(step));
    setStep(nextStep);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }

  async function completeSessionItem(rating: FsrsRating) {
    if (!sessionId || !topicId) return;
    await completeStudySessionItem(sessionId, topicId, rating);
  }

  if (!topicId) return null;

  const topicName = TOPIC_META[topicId]?.name ?? topicId;

  if (loading) {
    return (
      <div className="flex flex-col items-center justify-center py-24 text-center">
        <Loader2 className="h-8 w-8 animate-spin text-primary mb-4" />
        <p className="text-sm font-semibold text-text-primary mb-1">Đang sinh tài liệu ôn tập cho "{topicName}"...</p>
        <p className="text-xs text-text-secondary">AI đang soạn nội dung lý thuyết và flashcard, có thể mất 30-90s.</p>
      </div>
    );
  }

  if (error || !materials) {
    return (
      <div className="flex flex-col items-center justify-center py-24 text-center">
        <AlertCircle className="h-10 w-10 text-danger mb-3" />
        <p className="text-sm font-semibold text-text-primary mb-1">Không sinh được bài học</p>
        <p className="text-xs text-text-secondary mb-4">{error ?? 'Lỗi không xác định'}</p>
        <Button variant="primary" onClick={() => navigate('/study-plan')}>
          <ArrowLeft className="h-4 w-4" /> Quay lại lộ trình
        </Button>
      </div>
    );
  }

  const lesson = adaptStudyMaterials(materials);

  return (
    <div className="pb-8">
      {/* Page header */}
      <div className="mb-4 flex flex-wrap items-center gap-2">
        <span className="text-2xl">📘</span>
        <h1 className="text-xl font-bold tracking-tight text-text-primary">{topicName}</h1>
        <Tag label="Bài học AI sinh" color="secondary" />
      </div>

      <Stepper current={step} completed={completedSteps} />

      {step === 0 && <TheoryStep content={lesson.theoryContent} onNext={() => goToStep(1)} />}
      {step === 1 && (
        <FlashcardStep
          flashcards={lesson.flashcards}
          onComplete={completeSessionItem}
          onNext={() => navigate('/study-plan')}
        />
      )}
    </div>
  );
}
