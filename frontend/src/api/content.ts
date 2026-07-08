import { getOrCreateStudentId } from './assessment';

// ============================================================
// API Client — Content generation (RAGEngine.create_study_package)
// ============================================================

const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';

// ── Khớp StudyPackage / Quiz / Question / Flashcard / ReviewSession
//    trong ai-service/src/modules/content/models/schemas.py ──
export interface GeneratedQuestion {
  text: string;
  options: string[];
  correct_index: number; // 0-based
  topic: string;
  bloom_level: string;
  explanation: string;
}

export interface GeneratedQuiz {
  id: string;
  topic: string;
  questions: GeneratedQuestion[];
}

export interface GeneratedFlashcard {
  front: string;
  back: string;
  tag: string;
}

export interface ReviewSessionPlan {
  topic: string;
  review_date: string; // YYYY-MM-DD
  interval_days: number;
  priority: number;
}

export interface StudyPackage {
  study_notes: string; // Markdown
  flashcards: GeneratedFlashcard[];
  quiz: GeneratedQuiz;
  spaced_repetition_plan: ReviewSessionPlan[];
}

export interface StudyMaterials {
  study_notes: string; // Markdown
  flashcards: GeneratedFlashcard[];
}

/**
 * Sinh content + quiz + flashcard cho một topic (topic_id theo bkt_topics.json,
 * ví dụ "binary_tree"). Gọi 3 lượt LLM ở backend nên có thể mất 30-90s.
 */
export async function generateStudyPackage(topicId: string, studentId?: string): Promise<StudyPackage> {
  const res = await fetch(`${API_BASE}/api/v1/content/generate`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    credentials: 'include',
    body: JSON.stringify({
      student_id: studentId || getOrCreateStudentId(),
      topic_id: topicId,
    }),
  });
  if (!res.ok) throw new Error(`Không sinh được nội dung ôn tập (${res.status})`);
  return res.json();
}

/**
 * Sinh nội dung ôn tập + flashcard cho một topic. Endpoint này chưa sinh quiz.
 */
export async function generateStudyMaterials(topicId: string, studentId?: string): Promise<StudyMaterials> {
  const res = await fetch(`${API_BASE}/api/v1/content/generate-materials`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    credentials: 'include',
    body: JSON.stringify({
      student_id: studentId || getOrCreateStudentId(),
      topic_id: topicId,
    }),
  });
  if (!res.ok) throw new Error(`Không sinh được nội dung ôn tập (${res.status})`);
  return res.json();
}

// ── Cache theo session để quay lại 1 topic không phải sinh AI lại từ đầu ──
const PACKAGE_KEY_PREFIX = 'study_package:';
const MATERIALS_KEY_PREFIX = 'study_materials:';

export function saveStudyPackage(topicId: string, pkg: StudyPackage) {
  sessionStorage.setItem(PACKAGE_KEY_PREFIX + topicId, JSON.stringify(pkg));
}

export function loadStudyPackage(topicId: string): StudyPackage | null {
  const raw = sessionStorage.getItem(PACKAGE_KEY_PREFIX + topicId);
  if (!raw) return null;
  try {
    return JSON.parse(raw) as StudyPackage;
  } catch {
    return null;
  }
}

export function saveStudyMaterials(topicId: string, materials: StudyMaterials) {
  sessionStorage.setItem(MATERIALS_KEY_PREFIX + topicId, JSON.stringify(materials));
}

export function loadStudyMaterials(topicId: string): StudyMaterials | null {
  const raw = sessionStorage.getItem(MATERIALS_KEY_PREFIX + topicId);
  if (!raw) return null;
  try {
    return JSON.parse(raw) as StudyMaterials;
  } catch {
    return null;
  }
}
