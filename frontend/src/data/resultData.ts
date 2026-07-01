// ============================================================
// Result Data — Kết quả & Skill theo từng môn học
// ============================================================
// 'lap-trinh-oop' vẫn dùng dữ liệu mock dưới đây. 4 môn còn lại (đã nối
// ngân hàng câu hỏi + BKT thật) dùng buildResultFromAssessment() ở cuối file.

import { getSubjectById } from './quizData';
import { TOPIC_META } from './bktTopics';
import type { StoredAssessmentResult } from '../api/assessment';

export interface SkillResult {
  name: string;
  score: number;
  total: number;
  percent: number;
  level: 'Thành thạo' | 'Tốt' | 'Trung bình' | 'Yếu';
  difficulty: 'Cơ bản' | 'Trung bình' | 'Nâng cao';
}

export interface SubjectResult {
  subjectId: string;
  subjectName: string;
  icon: string;
  color: string;
  totalScore: number;
  totalMax: number;
  correct: number;
  wrong: number;
  skipped: number;
  totalQuestions: number;
  timeMinutes: number;
  rating: string;
  ratingPercent: number;
  skills: SkillResult[];
  aiComment: string;
  strengths: string[];
  weaknesses: string[];
}

function getLevel(percent: number): 'Tốt' | 'Trung bình' | 'Yếu' {
  if (percent >= 70) return 'Tốt';
  if (percent >= 50) return 'Trung bình';
  return 'Yếu';
}

function getRating(percent: number): string {
  if (percent >= 85) return 'Xuất sắc';
  if (percent >= 70) return 'Tốt';
  if (percent >= 55) return 'Trung bình khá';
  if (percent >= 40) return 'Trung bình';
  return 'Cần cải thiện';
}

// ────────────────────────────────────────────────────────────
// 4. Lập trình OOP
// ────────────────────────────────────────────────────────────
const oopSkills: SkillResult[] = [
  { name: 'Class & Object', score: 9, total: 10, percent: 90, level: 'Tốt', difficulty: 'Cơ bản' },
  { name: 'Encapsulation (Đóng gói)', score: 8, total: 10, percent: 80, level: 'Tốt', difficulty: 'Cơ bản' },
  { name: 'Inheritance (Kế thừa)', score: 8, total: 10, percent: 80, level: 'Tốt', difficulty: 'Cơ bản' },
  { name: 'Polymorphism (Đa hình)', score: 7, total: 10, percent: 70, level: 'Tốt', difficulty: 'Trung bình' },
  { name: 'Abstraction (Trừu tượng)', score: 6, total: 10, percent: 60, level: 'Trung bình', difficulty: 'Trung bình' },
  { name: 'Interface vs Abstract Class', score: 5, total: 10, percent: 50, level: 'Trung bình', difficulty: 'Trung bình' },
  { name: 'SOLID Principles', score: 4, total: 10, percent: 40, level: 'Yếu', difficulty: 'Nâng cao' },
  { name: 'Design Patterns', score: 3, total: 10, percent: 30, level: 'Yếu', difficulty: 'Nâng cao' },
];

// ============================================================
// Helper: tính summary từ skills
// ============================================================
function buildResult(
  subjectId: string,
  subjectName: string,
  icon: string,
  color: string,
  skills: SkillResult[],
  timeMinutes: number,
  aiComment: string,
): SubjectResult {
  const avgPercent = Math.round(skills.reduce((s, sk) => s + sk.percent, 0) / skills.length);
  const totalQ = skills.length * 2; // giả lập 2 câu / skill
  const correct = Math.round((avgPercent / 100) * totalQ);
  const wrong = totalQ - correct - Math.floor(Math.random() * 2);
  const skipped = totalQ - correct - wrong;

  const strengths = skills.filter((s) => s.level === 'Tốt').map((s) => s.name);
  const weaknesses = skills.filter((s) => s.level === 'Yếu').map((s) => s.name);

  return {
    subjectId,
    subjectName,
    icon,
    color,
    totalScore: avgPercent,
    totalMax: 100,
    correct: Math.max(0, correct),
    wrong: Math.max(0, wrong),
    skipped: Math.max(0, skipped),
    totalQuestions: totalQ,
    timeMinutes,
    rating: getRating(avgPercent),
    ratingPercent: avgPercent,
    skills,
    aiComment,
    strengths,
    weaknesses,
  };
}

// ============================================================
// Registry
// ============================================================
const RESULTS_MAP: Record<string, SubjectResult> = {
  'lap-trinh-oop': buildResult(
    'lap-trinh-oop', 'Lập trình hướng đối tượng', '🏗️', 'warning', oopSkills, 11,
    'Bạn hiểu rõ các nguyên lý OOP cơ bản (Class, Encapsulation, Inheritance). Cần tập trung vào SOLID Principles và Design Patterns để nâng cao kỹ năng thiết kế phần mềm.',
  ),
};

export function getResultBySubjectId(id: string): SubjectResult | undefined {
  return RESULTS_MAP[id];
}

export { getLevel, getRating };

// ============================================================
// Dựng SubjectResult từ kết quả thật (ngân hàng câu hỏi + BKT)
// ============================================================
export function buildResultFromAssessment(
  subjectId: string,
  stored: StoredAssessmentResult,
): SubjectResult | undefined {
  const subject = getSubjectById(subjectId);
  if (!subject) return undefined;

  const { submitResponse, totalQuestionsAssigned, timeMinutes } = stored;

  // Đếm số câu đúng/tổng theo từng topic dựa trên kết quả thực tế đã làm
  const topicStats = new Map<string, { correct: number; total: number }>();
  for (const item of submitResponse.results) {
    for (const topicId of item.topics) {
      const stat = topicStats.get(topicId) ?? { correct: 0, total: 0 };
      stat.total += 1;
      if (item.is_correct) stat.correct += 1;
      topicStats.set(topicId, stat);
    }
  }

  const skills: SkillResult[] = submitResponse.updated_skills.map((sk) => {
    const stat = topicStats.get(sk.skill_id) ?? { correct: 0, total: 0 };
    const meta = TOPIC_META[sk.skill_id];
    return {
      name: meta?.name ?? sk.skill_id,
      score: stat.correct,
      total: stat.total,
      percent: Math.round(sk.p_mastery * 100),
      level: sk.level as SkillResult['level'],
      difficulty: meta?.difficulty ?? 'Trung bình',
    };
  });

  const correct = submitResponse.results.filter((r) => r.is_correct).length;
  const wrong = submitResponse.results.length - correct;
  const skipped = Math.max(0, totalQuestionsAssigned - submitResponse.results.length);
  const totalScore = Math.round(submitResponse.score * 100);

  const strengths = skills.filter((s) => s.level === 'Tốt' || s.level === 'Thành thạo').map((s) => s.name);
  const weaknesses = skills.filter((s) => s.level === 'Yếu').map((s) => s.name);

  const aiComment = weaknesses.length > 0
    ? `BKT đã ghi nhận bạn cần tập trung ôn tập ${weaknesses.length} chủ đề: ${weaknesses.slice(0, 3).join(', ')}${weaknesses.length > 3 ? '...' : ''}. Lộ trình ôn tập tiếp theo sẽ được cá nhân hóa dựa trên kết quả này.`
    : 'Bạn thể hiện tốt ở hầu hết các chủ đề được đánh giá. Hãy tiếp tục duy trì và thử thách bản thân với các bài tập nâng cao hơn!';

  return {
    subjectId,
    subjectName: subject.name,
    icon: subject.icon,
    color: subject.color,
    totalScore,
    totalMax: 100,
    correct,
    wrong,
    skipped,
    totalQuestions: totalQuestionsAssigned,
    timeMinutes,
    rating: getRating(totalScore),
    ratingPercent: totalScore,
    skills,
    aiComment,
    strengths,
    weaknesses,
  };
}
