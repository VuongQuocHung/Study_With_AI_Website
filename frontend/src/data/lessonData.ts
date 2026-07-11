// ============================================================
// Lesson shapes — dựng từ StudyPackage thật do AI sinh
// ============================================================
// Trước đây là 1 bài học mock cố định ("SQL JOIN"); giờ LessonPage gọi
// api/content.ts::generateStudyMaterials(topicId) rồi adapt sang các shape
// dưới đây cho TheoryStep/FlashcardStep hiển thị. Adapter full StudyPackage
// vẫn được giữ lại cho luồng quiz sau này.

import type { StudyMaterials, StudyPackage } from '../api/content';

export interface Flashcard {
  id: string;
  front: string;
  back: string;
  example?: string;
}

export interface QuizOption {
  label: string;
  text: string;
}

export interface QuizQuestion {
  id: string;
  question: string;
  code?: string;
  options: QuizOption[];
  correctAnswer: string; // label: 'A','B','C','D'
  explanation: string;
}

export interface AdaptedLesson {
  theoryContent: string; // Markdown, render trực tiếp bằng <Markdown variant="article">
  flashcards: Flashcard[];
  quizQuestions: QuizQuestion[];
}

export interface AdaptedStudyMaterials {
  theoryContent: string;
  flashcards: Flashcard[];
}

const ANSWER_LABELS = ['A', 'B', 'C', 'D', 'E', 'F'];

/** Chuyển StudyPackage (backend) sang shape mà các Step component đang dùng. */
export function adaptStudyPackage(pkg: StudyPackage): AdaptedLesson {
  return {
    theoryContent: pkg.study_notes,
    flashcards: pkg.flashcards.map((fc, i) => ({
      id: `fc-${i}`,
      front: fc.front,
      back: fc.back,
    })),
    quizQuestions: pkg.quiz.questions.map((q, i) => ({
      id: `q-${i}`,
      question: q.text,
      options: q.options.map((text, j) => ({ label: ANSWER_LABELS[j] ?? String(j), text })),
      correctAnswer: ANSWER_LABELS[q.correct_index] ?? 'A',
      explanation: q.explanation,
    })),
  };
}

export function adaptStudyMaterials(materials: StudyMaterials): AdaptedStudyMaterials {
  return {
    theoryContent: materials.study_notes,
    flashcards: materials.flashcards.map((fc, i) => ({
      id: `fc-${i}`,
      front: fc.front,
      back: fc.back,
    })),
  };
}
