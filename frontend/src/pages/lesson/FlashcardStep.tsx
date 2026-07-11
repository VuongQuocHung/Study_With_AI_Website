import { useState, useEffect, useCallback } from 'react';
import { Button, ProgressBar } from '../../components/ui';
import type { Flashcard } from '../../data/lessonData';
import type { FsrsRating } from '../../api/assessment';
import { AlertCircle, CheckCircle2, Loader2, SkipForward } from 'lucide-react';

type Rating = 'forgot' | 'fuzzy' | 'known';

interface Props {
  flashcards: Flashcard[];
  onNext: () => void;
  onComplete?: (rating: FsrsRating) => Promise<void> | void;
}

export default function FlashcardStep({ flashcards, onNext, onComplete }: Props) {
  const [queue, setQueue] = useState<Flashcard[]>([...flashcards]);
  const [currentIdx, setCurrentIdx] = useState(0);
  const [flipped, setFlipped] = useState(false);
  const [reviewed, setReviewed] = useState(0);
  const [ratings, setRatings] = useState<Record<string, Rating>>({});
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);

  const total = flashcards.length;
  const card = queue[currentIdx] ?? null;
  const progress = Math.round((reviewed / total) * 100);

  const flipCard = useCallback(() => setFlipped((f) => !f), []);

  // Keyboard: Space to flip
  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      if (e.code === 'Space') { e.preventDefault(); flipCard(); }
    }
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [flipCard]);

  function rate(r: Rating) {
    if (!card) return;
    setRatings((prev) => ({ ...prev, [card.id]: r }));

    if (r === 'forgot') {
      // Push to end of queue for re-review
      setQueue((prev) => {
        const copy = [...prev];
        copy.push(card);
        return copy;
      });
    }

    setReviewed((p) => p + 1);
    setFlipped(false);

    if (currentIdx + 1 < queue.length + (r === 'forgot' ? 1 : 0)) {
      setCurrentIdx((i) => i + 1);
    }
  }

  const isFinished = currentIdx >= queue.length && queue.length > 0;

  function finalFsrsRating(): FsrsRating {
    const finalRatings = Object.values(ratings);
    const forgot = finalRatings.filter((r) => r === 'forgot').length;
    const fuzzy = finalRatings.filter((r) => r === 'fuzzy').length;
    const known = finalRatings.filter((r) => r === 'known').length;

    if (forgot > 0) return 'again';
    if (fuzzy > known) return 'hard';
    if (known === total && total > 0) return 'easy';
    return 'good';
  }

  async function finishReview() {
    if (submitting) return;
    setSubmitError(null);
    setSubmitting(true);
    try {
      await onComplete?.(finalFsrsRating());
      onNext();
    } catch (err) {
      setSubmitError(err instanceof Error ? err.message : 'Không cập nhật được phiên ôn tập');
    } finally {
      setSubmitting(false);
    }
  }

  // ── Finished Screen ──
  if (isFinished) {
    const known = Object.values(ratings).filter((r) => r === 'known').length;
    return (
      <div className="mx-auto max-w-lg text-center py-12">
        <span className="text-6xl block mb-4">🎯</span>
        <h2 className="text-2xl font-bold text-text-primary mb-2">Hoàn thành Flashcard!</h2>
        <p className="text-sm text-text-secondary mb-6">
          Bạn đã nhớ {known}/{total} thẻ. Quiz cho chủ đề này sẽ được bổ sung sau.
        </p>
        {submitError && (
          <div className="mb-4 flex items-center justify-center gap-2 rounded-lg border border-danger/20 bg-danger/5 px-3 py-2 text-sm text-danger">
            <AlertCircle className="h-4 w-4" />
            {submitError}
          </div>
        )}
        <Button
          size="lg"
          onClick={() => void finishReview()}
          disabled={submitting}
          icon={submitting ? <Loader2 className="h-5 w-5 animate-spin" /> : <CheckCircle2 className="h-5 w-5" />}
        >
          {submitting ? 'Đang lưu...' : 'Hoàn tất ôn tập'}
        </Button>
      </div>
    );
  }

  if (!card) return null;

  return (
    <div className="mx-auto max-w-lg">
      {/* Progress */}
      <div className="mb-6">
        <div className="flex items-center justify-between mb-1.5">
          <span className="text-sm font-semibold text-text-primary">Thẻ {Math.min(currentIdx + 1, total)} / {total}</span>
          <span className="text-xs text-text-secondary">{progress}%</span>
        </div>
        <ProgressBar value={progress} size="sm" color="bg-secondary" />
      </div>

      {/* Flashcard with 3D flip */}
      <div
        className="relative cursor-pointer select-none"
        style={{ perspective: '1200px' }}
        onClick={flipCard}
      >
        <div
          className="relative w-full transition-transform duration-600 ease-in-out"
          style={{
            transformStyle: 'preserve-3d',
            transform: flipped ? 'rotateY(180deg)' : 'rotateY(0deg)',
            transitionDuration: '0.6s',
          }}
        >
          {/* Front */}
          <div
            className="w-full rounded-2xl border-2 border-border bg-white p-8 shadow-lg min-h-[280px] flex flex-col items-center justify-center text-center"
            style={{ backfaceVisibility: 'hidden' }}
          >
            <span className="text-4xl mb-4">🤔</span>
            <p className="text-lg font-bold text-text-primary leading-snug">{card.front}</p>
            <p className="mt-4 text-xs text-text-secondary">Nhấn để lật thẻ • hoặc nhấn Space</p>
          </div>

          {/* Back */}
          <div
            className="absolute inset-0 w-full rounded-2xl border-2 border-secondary/30 bg-gradient-to-br from-secondary/5 to-white p-8 shadow-lg min-h-[280px] flex flex-col items-center justify-center text-center"
            style={{ backfaceVisibility: 'hidden', transform: 'rotateY(180deg)' }}
          >
            <span className="text-4xl mb-4">💡</span>
            <p className="text-sm font-medium text-text-primary leading-relaxed mb-3">{card.back}</p>
            {card.example && (
              <div className="mt-2 w-full rounded-lg bg-gray-50 border border-border p-3">
                <p className="text-xs text-text-secondary italic">
                  <span className="font-semibold text-secondary">VD:</span> {card.example}
                </p>
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Rating buttons (shown only when flipped) */}
      <div className={`mt-6 flex gap-3 transition-all duration-300 ${flipped ? 'opacity-100 translate-y-0' : 'opacity-0 translate-y-4 pointer-events-none'}`}>
        <button
          onClick={() => rate('forgot')}
          className="flex-1 rounded-xl border-2 border-danger/30 bg-danger/5 py-3 text-sm font-semibold text-danger transition-all hover:bg-danger/10 hover:border-danger/50 hover:shadow-sm"
        >
          😓 Chưa nhớ
        </button>
        <button
          onClick={() => rate('fuzzy')}
          className="flex-1 rounded-xl border-2 border-warning/30 bg-warning/5 py-3 text-sm font-semibold text-warning transition-all hover:bg-warning/10 hover:border-warning/50 hover:shadow-sm"
        >
          🤔 Mờ nhạt
        </button>
        <button
          onClick={() => rate('known')}
          className="flex-1 rounded-xl border-2 border-success/30 bg-success/5 py-3 text-sm font-semibold text-success transition-all hover:bg-success/10 hover:border-success/50 hover:shadow-sm"
        >
          😊 Đã nhớ
        </button>
      </div>

      {/* Skip */}
      <div className="mt-6 text-center">
        <Button variant="ghost" size="sm" onClick={onNext} icon={<SkipForward className="h-3.5 w-3.5" />}>
          Bỏ qua flashcard và quay lại lộ trình
        </Button>
      </div>
    </div>
  );
}
