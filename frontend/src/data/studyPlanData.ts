// ============================================================
// Lộ trình Ôn tập — dựng từ StudyPlanResponse thật (BKT + FSRS)
// ============================================================
// Trước đây là mock tĩnh; giờ build động từ /api/v1/fsrs/study-plan/{id}
// (xem buildStudyPlanFromApi). Đơn vị "topic" ở đây là 1 BKT topic_id,
// không còn là 1 môn học — mỗi topic_id sẽ có content/quiz/flashcard
// riêng do AI sinh khi sinh viên bấm vào (xem LessonPage + api/content.ts).

import { SUBJECTS } from './quizData';
import { TOPIC_META } from './bktTopics';
import type { StudyPlanResponse } from '../api/assessment';

export type TopicLevel = 'Yếu' | 'Trung bình' | 'Tốt' | 'Thành thạo';
export type TopicStatus = 'available' | 'completed';

export interface StudyTopic {
  id: string; // topic_id, ví dụ "binary_tree"
  order: number;
  name: string;
  icon: string;
  subjectName: string | null;
  level: TopicLevel;
  pMastery: number; // 0..1
  description: string;
  dateLabel: string; // "Ôn lại: 20/06" hoặc "Đã ôn: 19/06"
  progress: number; // 0-100, = round(pMastery * 100)
  status: TopicStatus;
  isStale: boolean;
}

export interface StudyPlan {
  topicCount: number;
  topics: StudyTopic[];
}

function iconForSubjectName(name: string | null): string {
  if (!name) return '📘';
  return SUBJECTS.find((s) => s.name === name)?.icon ?? '📘';
}

function formatDate(iso: string): string {
  const d = new Date(iso);
  return d.toLocaleDateString('vi-VN', { day: '2-digit', month: '2-digit' });
}

/** Build StudyPlan hiển thị được từ response thật của /fsrs/study-plan. */
export function buildStudyPlanFromApi(response: StudyPlanResponse): StudyPlan {
  const scheduledTopics: StudyTopic[] = response.scheduled.map((item) => ({
    id: item.skill_id,
    order: 0,
    name: TOPIC_META[item.skill_id]?.name ?? item.skill_id,
    icon: iconForSubjectName(item.subject),
    subjectName: item.subject,
    level: item.level as TopicLevel,
    pMastery: item.p_mastery,
    description: `Mức độ hiện tại: ${item.level} (P(L) = ${Math.round(item.p_mastery * 100)}%). Hệ thống đề xuất ôn lại chủ đề này.`,
    dateLabel: `Ôn lại: ${formatDate(item.next_review)}`,
    progress: Math.round(item.p_mastery * 100),
    status: 'available',
    isStale: false,
  }));

  const optionalTopics: StudyTopic[] = response.optional.map((item) => ({
    id: item.skill_id,
    order: 0,
    name: TOPIC_META[item.skill_id]?.name ?? item.skill_id,
    icon: iconForSubjectName(item.subject),
    subjectName: item.subject,
    level: item.level as TopicLevel,
    pMastery: item.p_mastery,
    description: item.is_stale
      ? `Bạn từng đạt mức ${item.level} nhưng đã lâu chưa ôn lại — nên xem lại để tránh quên.`
      : `Bạn đang ở mức ${item.level} cho chủ đề này. Có thể ôn thêm nếu muốn.`,
    dateLabel: item.last_reviewed_at ? `Đã ôn: ${formatDate(item.last_reviewed_at)}` : 'Chưa từng ôn',
    progress: Math.round(item.p_mastery * 100),
    status: item.is_stale ? 'available' : 'completed',
    isStale: item.is_stale,
  }));

  // scheduled đã sort theo next_review, optional đã sort theo (stale, p_mastery) — giữ nguyên thứ tự ưu tiên.
  const topics = [...scheduledTopics, ...optionalTopics].map((t, i) => ({ ...t, order: i + 1 }));

  return { topicCount: topics.length, topics };
}
