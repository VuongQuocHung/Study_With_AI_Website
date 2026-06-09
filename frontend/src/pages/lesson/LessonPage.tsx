import { useState } from 'react';
import { lessonData } from '../../data/lessonData';
import { Tag } from '../../components/ui';
import { CheckCircle2 } from 'lucide-react';
import TheoryStep from './TheoryStep';
import FlashcardStep from './FlashcardStep';
import QuizStep from './QuizStep';

// ── Step definitions ──
const STEPS = [
  { key: 'theory', label: 'Ôn lý thuyết', icon: '📖' },
  { key: 'flashcard', label: 'Flashcard', icon: '🃏' },
  { key: 'quiz', label: 'Mini Quiz', icon: '📝' },
] as const;

type StepKey = (typeof STEPS)[number]['key'];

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
            {/* Step circle */}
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

            {/* Connector line */}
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
  const [step, setStep] = useState(0);
  const [completedSteps, setCompletedSteps] = useState<Set<number>>(new Set());
  const lesson = lessonData;

  function goToStep(nextStep: number) {
    setCompletedSteps((prev) => new Set(prev).add(step));
    setStep(nextStep);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }

  return (
    <div className="pb-8">
      {/* Page header */}
      <div className="mb-4 flex flex-wrap items-center gap-2">
        <span className="text-2xl">{lesson.icon}</span>
        <h1 className="text-xl font-bold tracking-tight text-text-primary">
          {lesson.subjectName} — {lesson.topicName}
        </h1>
        <Tag label="Bài học" color="secondary" />
      </div>

      {/* Stepper */}
      <Stepper current={step} completed={completedSteps} />

      {/* Step content */}
      {step === 0 && (
        <TheoryStep sections={lesson.theorySections} onNext={() => goToStep(1)} />
      )}
      {step === 1 && (
        <FlashcardStep flashcards={lesson.flashcards} onNext={() => goToStep(2)} />
      )}
      {step === 2 && (
        <QuizStep questions={lesson.quizQuestions} subjectId={lesson.subjectId} />
      )}
    </div>
  );
}
