// ============================================================
// Lộ trình Ôn tập — dựng từ StudyPlanResponse thật (BKT + FSRS)
// ============================================================
// Trước đây là mock tĩnh; giờ build động từ /api/v1/fsrs/study-plan/{id}
// (xem buildStudyPlanFromApi). Đơn vị "topic" ở đây là 1 BKT topic_id,
// không còn là 1 môn học — mỗi topic_id sẽ có content/quiz/flashcard
// riêng do AI sinh khi sinh viên bấm vào (xem LessonPage + api/content.ts).

import type { StudyPlanResponse, StudySessionResponse } from '../api/assessment';

export type TopicLevel = 'Yếu' | 'Trung bình' | 'Tốt' | 'Thành thạo';
export type TopicStatus = 'available' | 'completed' | 'locked';

export interface StudyTopic {
  id: string; // topic_id, ví dụ "binary_tree"
  sessionId?: string | null;
  order: number;
  name: string;
  icon: string;
  subjectName: string | null;
  subjectColor: string | null;
  level: TopicLevel;
  pMastery: number; // 0..1
  description: string;
  dateLabel: string; // "Ôn lại: 20/06" hoặc "Đã ôn: 19/06"
  progress: number; // 0-100, = round(pMastery * 100)
  status: TopicStatus;
  isStale: boolean;
  lockedUntil: string | null;
  quizCooldownUntil: string | null;
}

export interface StudyPlan {
  topicCount: number;
  topics: StudyTopic[];
}

const MASTERED_P_MASTERY_THRESHOLD = 0.8;
const MASTERED_MASTERY_LEVELS = new Set(['very_good', 'excellent']);

function isTopicMastered(pMastery: number, masteryLevel?: string | null): boolean {
  return pMastery >= MASTERED_P_MASTERY_THRESHOLD
    || (masteryLevel ? MASTERED_MASTERY_LEVELS.has(masteryLevel) : false);
}

function formatDate(iso: string): string {
  const d = new Date(iso);
  return d.toLocaleDateString('vi-VN', { day: '2-digit', month: '2-digit' });
}

function formatDateTime(iso: string): string {
  const d = new Date(iso);
  return d.toLocaleString('vi-VN', {
    day: '2-digit',
    month: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  });
}

function getFutureIso(iso: string | null | undefined): string | null {
  if (!iso) return null;
  const timestamp = new Date(iso).getTime();
  if (!Number.isFinite(timestamp) || timestamp <= Date.now()) return null;
  return iso;
}

/** Build StudyPlan hiển thị được từ response thật của /fsrs/study-plan. */
export function buildStudyPlanFromApi(response: StudyPlanResponse): StudyPlan {
  const scheduledTopics: StudyTopic[] = response.scheduled.map((item) => ({
    id: item.skill_id,
    order: 0,
    name: item.skill_name || item.skill_id,
    icon: item.subject_icon || '📘',
    subjectName: item.subject_name || item.subject || null,
    subjectColor: item.subject_color || null,
    level: item.level as TopicLevel,
    pMastery: item.p_mastery,
    description: `Mức độ hiện tại: ${item.level} (P(L) = ${Math.round(item.p_mastery * 100)}%). Hệ thống đề xuất ôn lại chủ đề này.`,
    dateLabel: `Ôn lại: ${formatDate(item.next_review)}`,
    progress: Math.round(item.p_mastery * 100),
    status: 'available',
    isStale: false,
    lockedUntil: null,
    quizCooldownUntil: null,
  }));

  const optionalTopics: StudyTopic[] = response.optional.map((item) => ({
    id: item.skill_id,
    order: 0,
    name: item.skill_name || item.skill_id,
    icon: item.subject_icon || '📘',
    subjectName: item.subject_name || item.subject || null,
    subjectColor: item.subject_color || null,
    level: item.level as TopicLevel,
    pMastery: item.p_mastery,
    description: item.is_stale
      ? `Bạn từng đạt mức ${item.level} nhưng đã lâu chưa ôn lại — nên xem lại để tránh quên.`
      : `Bạn đang ở mức ${item.level} cho chủ đề này. Có thể ôn thêm nếu muốn.`,
    dateLabel: item.last_reviewed_at ? `Đã ôn: ${formatDate(item.last_reviewed_at)}` : 'Chưa từng ôn',
    progress: Math.round(item.p_mastery * 100),
    status: !item.is_stale && isTopicMastered(item.p_mastery) ? 'completed' : 'available',
    isStale: item.is_stale,
    lockedUntil: null,
    quizCooldownUntil: null,
  }));

  // scheduled đã sort theo next_review, optional đã sort theo (stale, p_mastery) — giữ nguyên thứ tự ưu tiên.
  const topics = [...scheduledTopics, ...optionalTopics].map((t, i) => ({ ...t, order: i + 1 }));

  return { topicCount: topics.length, topics };
}

/** Build StudyPlan từ daily study session đã materialize. */
export function buildStudyPlanFromSession(response: StudySessionResponse): StudyPlan {
  const topics: StudyTopic[] = response.items.map((item, index) => {
    const quizCooldownUntil = getFutureIso(item.cooldown_until);
    const isMastered = isTopicMastered(item.p_mastery, item.mastery_level);
    const status: TopicStatus = isMastered
      ? 'completed'
      : item.is_available && item.status !== 'locked'
        ? 'available'
        : 'locked';
    const isOptionalWaiting = item.reason === 'optional_waiting';
    const isQuizCoolingDown = Boolean(quizCooldownUntil);
    const lockedUntil = quizCooldownUntil || item.locked_until || item.due_at;
    const nextDate = lockedUntil || item.due_at || response.generated_at;
    const description = isQuizCoolingDown
      ? `Bạn vừa hoàn thành quiz chủ đề này. Có thể làm quiz lại sau ${formatDateTime(quizCooldownUntil!)}.`
      : isOptionalWaiting
      ? `Chủ đề này đã thành thạo và nằm trong slot ôn phụ. Hãy hoàn thành lượt ôn chính trước khi mở khóa.`
      : status === 'locked'
        ? `Chủ đề này đã được xếp vào lộ trình, nhưng chưa tới thời điểm ôn.`
        : item.is_optional
          ? `Bạn đang ở mức ${item.level} cho chủ đề này. Có thể ôn thêm sau khi hoàn thành lượt chính.`
          : `Mức độ hiện tại: ${item.level} (P(L) = ${Math.round(item.p_mastery * 100)}%). Hệ thống đề xuất ôn lại chủ đề này.`;
    const dateLabel = isQuizCoolingDown
      ? `Làm quiz lại: ${formatDateTime(quizCooldownUntil!)}`
      : isOptionalWaiting
      ? 'Mở sau lượt ôn chính'
      : status === 'locked'
        ? `Mở vào: ${formatDate(nextDate)}`
        : `Ôn lại: ${formatDate(nextDate)}`;

    return {
      id: item.topic_id,
      sessionId: response.session_id,
      order: index + 1,
      name: item.topic_name || item.topic_id,
      icon: item.course_icon || '📘',
      subjectName: item.course_name || item.course_id || null,
      subjectColor: item.course_color || null,
      level: item.level as TopicLevel,
      pMastery: item.p_mastery,
      description,
      dateLabel,
      progress: Math.round(item.p_mastery * 100),
      status,
      isStale: false,
      lockedUntil,
      quizCooldownUntil,
    };
  });

  return { topicCount: topics.length, topics };
}
