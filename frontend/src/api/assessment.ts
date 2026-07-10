// ============================================================
// API Client — Assessment & BKT (ai-service backend)
// ============================================================

const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8001';
const BACKEND_URL = import.meta.env.VITE_BACKEND_URL || 'http://localhost:8000';
const STUDENT_ID_KEY = 'student_id';
const STUDY_PLAN_CACHE_PREFIX = 'study_plan:';
const STUDY_PLAN_CACHE_TTL_MS = 15 * 60 * 1000;
const COURSE_PROGRESS_CACHE_KEY = 'course_progress:me';
const COURSE_PROGRESS_CACHE_TTL_MS = 15 * 60 * 1000;
const EXAM_HISTORY_CACHE_PREFIX = 'exam_history:';

interface TimedCacheEntry<T> {
  cached_at: number;
  data: T;
}

function loadTimedCache<T>(key: string, ttlMs: number): T | null {
  try {
    const raw = localStorage.getItem(key);
    if (!raw) return null;

    const entry = JSON.parse(raw) as TimedCacheEntry<T>;
    if (!entry?.data || typeof entry.cached_at !== 'number') return null;
    if (Date.now() - entry.cached_at >= ttlMs) return null;

    return entry.data;
  } catch {
    return null;
  }
}

function saveTimedCache<T>(key: string, data: T) {
  try {
    const entry: TimedCacheEntry<T> = {
      cached_at: Date.now(),
      data,
    };
    localStorage.setItem(key, JSON.stringify(entry));
  } catch {
    // Cache chỉ tối ưu UX, lỗi storage không nên chặn người dùng.
  }
}

function clearCacheByPrefix(prefix: string) {
  try {
    Object.keys(localStorage)
      .filter((key) => key.startsWith(prefix))
      .forEach((key) => localStorage.removeItem(key));
  } catch {
    // Không chặn luồng chính nếu localStorage lỗi.
  }
}

export function getOrCreateStudentId(): string {
  try {
    const userStr = localStorage.getItem('user');
    if (userStr) {
      const user = JSON.parse(userStr);
      if (user && user._id) {
        return user._id;
      }
    }
  } catch (err) {
    console.error('Lỗi khi đọc user từ localStorage:', err);
  }

  let id = localStorage.getItem(STUDENT_ID_KEY);
  if (!id) {
    id = `sv_${Math.random().toString(36).slice(2, 10)}`;
    localStorage.setItem(STUDENT_ID_KEY, id);
  }
  return id;
}

// ── Assessment types (khớp schema AssessmentXxx trong ai-service/src/core/schemas.py) ──
export interface AssessmentQuestion {
  id: string;
  subject: string;
  topics: string[];
  question: string;
  options: Record<string, string>; // {A: '...', B: '...', C: '...', D: '...'}
  difficulty: string;
}

export interface AssessmentResponse {
  subject: string;
  questions: AssessmentQuestion[];
  duration?: number;
}

export interface AssessmentResultItem {
  question_id: string;
  topics: string[];
  is_correct: boolean;
  correct_answer: string;
  explanation: string;
}

export interface SkillMastery {
  skill_id: string;
  p_mastery: number;
  level: string;
  is_mastered: boolean;
  attempts: number;
  accuracy: number;
  predict_correct: number;
}

export interface AssessmentSubmitResponse {
  student_id: string;
  subject: string;
  score: number;
  results: AssessmentResultItem[];
  updated_skills: SkillMastery[];
  weak_skills: string[];
}

export async function fetchAssessment(subject: string): Promise<AssessmentResponse> {
  const res = await fetch(`${API_BASE}/api/v1/assessment/${subject}`, {
    credentials: 'include'
  });
  if (!res.ok) throw new Error(`Không tải được đề (${res.status})`);
  return res.json();
}

export async function fetchExamQuestions(examId: string): Promise<AssessmentResponse> {
  const res = await fetch(`${BACKEND_URL}/courses/exams/${examId}/questions`, {
    credentials: 'include'
  });
  if (!res.ok) throw new Error(`Không tải được đề thi (${res.status})`);
  return res.json();
}

export async function submitAssessment(
  subject: string,
  answers: { question_id: string; selected: string }[],
): Promise<AssessmentSubmitResponse> {
  const res = await fetch(`${API_BASE}/api/v1/assessment/submit`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    credentials: 'include',
    body: JSON.stringify({ student_id: getOrCreateStudentId(), subject, answers }),
  });
  if (!res.ok) throw new Error(`Không nộp được bài (${res.status})`);
  const data = await res.json();
  clearStudyPlanCache(data.student_id);
  clearCourseProgressCache();
  clearExamHistoryCache(data.student_id);
  return data;
}

export async function submitExam(
  examId: string,
  answers: { question_id: string; selected: string }[],
  durationMs?: number, // Truyền thời gian làm bài (ms)
): Promise<AssessmentSubmitResponse> {
  const res = await fetch(`${BACKEND_URL}/courses/exams/${examId}/submit`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    credentials: 'include',
    body: JSON.stringify({ answers, duration_ms: durationMs }),
  });
  if (!res.ok) throw new Error(`Không nộp được bài thi (${res.status})`);
  const data = await res.json();
  clearStudyPlanCache(data.student_id);
  clearCourseProgressCache();
  clearExamHistoryCache(data.student_id);
  return data;
}

// ── Cập nhật BKT từ một lượt luyện tập (mini quiz do AI sinh trong LessonPage,
//    hoặc bất kỳ nơi nào khác cần ghi nhận đúng/sai theo skill_id) ──
export interface SkillResponseInput {
  skill_id: string;
  is_correct: boolean;
  question_id?: string;
}

export interface BktUpdateResponse {
  student_id: string;
  updated_skills: SkillMastery[];
  weak_skills: string[];
}

export async function submitBktResponses(
  responses: SkillResponseInput[],
  studentId?: string,
): Promise<BktUpdateResponse> {
  const id = studentId || getOrCreateStudentId();
  const res = await fetch(`${API_BASE}/api/v1/bkt/update`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    credentials: 'include',
    body: JSON.stringify({ student_id: id, responses }),
  });
  if (!res.ok) throw new Error(`Không cập nhật được mức thành thạo (${res.status})`);
  const data = await res.json();
  clearStudyPlanCache(id);
  clearCourseProgressCache();
  return data;
}

// ── BKT dashboard (khớp BKTDashboardResponse trong ai-service) ──
export interface BktPriorityItem {
  skill_id: string;
  p_mastery: number;
  level: string;
  attempts: number;
  subject: string | null;
}

export interface BktDashboardResponse {
  student_id: string;
  skills: SkillMastery[];
  priority_review: BktPriorityItem[];
  overall_mastery: number;
}

export async function fetchBktDashboard(studentId?: string): Promise<BktDashboardResponse> {
  const id = studentId || getOrCreateStudentId();
  const res = await fetch(`${API_BASE}/api/v1/bkt/dashboard/${id}`, {
    credentials: 'include'
  });
  if (!res.ok) throw new Error(`Không tải được dữ liệu BKT (${res.status})`);
  return res.json();
}

// ── Study plan (BKT → FSRS bridge, khớp StudyPlanResponse trong ai-service) ──
export interface ScheduledReviewItem {
  skill_id: string;
  skill_name: string | null;
  subject: string | null;
  subject_name: string | null;
  subject_icon: string | null;
  subject_color: string | null;
  level: string;
  p_mastery: number;
  next_review: string; // ISO datetime
  interval_days: number;
  stability: number;
  difficulty: number;
}

export interface OptionalReviewItem {
  skill_id: string;
  skill_name: string | null;
  subject: string | null;
  subject_name: string | null;
  subject_icon: string | null;
  subject_color: string | null;
  level: string;
  p_mastery: number;
  last_reviewed_at: string | null; // ISO datetime
  is_stale: boolean;
}

export interface StudyPlanResponse {
  student_id: string;
  subject: string | null;
  scheduled: ScheduledReviewItem[];
  optional: OptionalReviewItem[];
  generated_at: string;
}

export type StudySessionItemStatus = 'pending' | 'completed' | 'skipped' | 'locked';
export type FsrsRating = 'again' | 'hard' | 'good' | 'easy';

export interface StudySessionItem {
  topic_id: string;
  topic_name: string | null;
  course_id: string;
  course_name: string | null;
  course_icon: string | null;
  course_color: string | null;
  mastery_level: string;
  level: string;
  p_mastery: number;
  reason: string;
  priority_score: number;
  status: StudySessionItemStatus;
  is_available: boolean;
  is_optional: boolean;
  is_required: boolean;
  locked_until: string | null;
  due_at: string | null;
  fsrs_state: string;
  stability: number;
  difficulty: number;
  completed_at: string | null;
  rating: string | null;
  daily_attempts: number;
  max_daily_attempts: number;
  daily_limit_reached: boolean;
  cooldown_until: string | null;
}

export interface StudySessionResponse {
  session_id: string;
  user_id: string;
  course_id: string | null;
  date: string;
  mode: string;
  status: 'active' | 'completed';
  daily_limit: number;
  preview_limit: number;
  optional_limit: number;
  available_count: number;
  locked_count: number;
  completed_count: number;
  total_backlog: number;
  items: StudySessionItem[];
  generated_at: string;
  started_at: string | null;
  completed_at: string | null;
}

interface StudyPlanCacheEntry {
  cached_at: number;
  data: StudyPlanResponse;
}

function getStudyPlanCacheKey(studentId?: string, subject?: string): string {
  const id = studentId || getOrCreateStudentId();
  return `${STUDY_PLAN_CACHE_PREFIX}${id}:${subject || 'all'}`;
}

export function loadCachedStudyPlan(
  studentId?: string,
  subject?: string,
): { data: StudyPlanResponse; isFresh: boolean } | null {
  try {
    const raw = localStorage.getItem(getStudyPlanCacheKey(studentId, subject));
    if (!raw) return null;

    const entry = JSON.parse(raw) as StudyPlanCacheEntry;
    if (!entry?.data || typeof entry.cached_at !== 'number') return null;

    return {
      data: entry.data,
      isFresh: Date.now() - entry.cached_at < STUDY_PLAN_CACHE_TTL_MS,
    };
  } catch {
    return null;
  }
}

export function saveCachedStudyPlan(
  response: StudyPlanResponse,
  studentId?: string,
  subject?: string,
) {
  try {
    const entry: StudyPlanCacheEntry = {
      cached_at: Date.now(),
      data: response,
    };
    localStorage.setItem(getStudyPlanCacheKey(studentId || response.student_id, subject), JSON.stringify(entry));
  } catch {
    // Cache chỉ tối ưu UX, lỗi storage không nên chặn người dùng.
  }
}

export function clearStudyPlanCache(studentId?: string) {
  const prefix = studentId ? `${STUDY_PLAN_CACHE_PREFIX}${studentId}:` : STUDY_PLAN_CACHE_PREFIX;
  clearCacheByPrefix(prefix);
}

export async function fetchStudyPlan(studentId?: string, subject?: string): Promise<StudyPlanResponse> {
  const id = studentId || getOrCreateStudentId();
  const qs = subject ? `?subject=${encodeURIComponent(subject)}` : '';
  const res = await fetch(`${API_BASE}/api/v1/fsrs/study-plan/${id}${qs}`, {
    credentials: 'include'
  });
  if (!res.ok) throw new Error(`Không tải được lộ trình ôn tập (${res.status})`);
  return res.json();
}

export async function fetchStudySession(
  studentId?: string,
  subject?: string,
): Promise<StudySessionResponse> {
  const id = studentId || getOrCreateStudentId();
  const qs = subject ? `?course_id=${encodeURIComponent(subject)}` : '';
  const res = await fetch(`${API_BASE}/api/v1/fsrs/study-session/${id}${qs}`, {
    credentials: 'include'
  });
  if (!res.ok) throw new Error(`Không tải được phiên ôn tập hôm nay (${res.status})`);
  return res.json();
}

export async function completeStudySessionItem(
  sessionId: string,
  topicId: string,
  rating?: FsrsRating,
): Promise<StudySessionResponse> {
  const res = await fetch(
    `${API_BASE}/api/v1/fsrs/study-session/${sessionId}/items/${topicId}/complete`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      credentials: 'include',
      body: JSON.stringify({ rating }),
    },
  );
  if (!res.ok) throw new Error(`Không cập nhật được phiên ôn tập (${res.status})`);
  return res.json();
}

// ── Tiến độ môn học (Course Progress) ──

export interface CourseProgressItem {
  course_id: string;       // ID của course
  name: string;            // Tên hiển thị (VD: "Cơ sở dữ liệu")
  icon: string;            // Emoji icon
  mastered_count: number;  // Số topic đã thành thạo
  total_count: number;     // Tổng số topic
  progress: number;        // Phần trăm hoàn thành (0–100)
  topics_started: number;
  avg_p_know: number;
  progress_status: 'pending' | 'ready' | 'failed';
  computed_at: string | null;
  review_tasks: EnrollmentReviewTask[];
  topics: EnrollmentTopicProgress[];
}

export interface EnrollmentTopicProgress {
  topic_id: string;
  topic_name: string;
  status: 'started' | 'not_started';
  mastery_level: string;
  p_know: number;
  is_mastered: boolean;
}

export interface EnrollmentReviewTask {
  topic_id: string;
  topic_name: string;
  mastery_level: string;
  p_know: number;
  due_at: string | null;
}

export interface EnrollmentSummary {
  total_courses: number;
  topics_mastered: number;
  topics_total: number;
  overall_progress: number;
}

export interface CourseProgressResponse {
  student_id: string;
  summary: EnrollmentSummary;
  courses: CourseProgressItem[];
}

/** Home/Dashboard read their materialized snapshot from Express enrollments. */
export async function fetchCourseProgress(): Promise<CourseProgressResponse> {
  const cached = loadTimedCache<CourseProgressResponse>(COURSE_PROGRESS_CACHE_KEY, COURSE_PROGRESS_CACHE_TTL_MS);
  if (cached) return cached;

  const res = await fetch(`${BACKEND_URL}/courses/enrollments/me`, {
    credentials: 'include'
  });
  if (!res.ok) throw new Error(`Không tải được tiến độ môn học (${res.status})`);
  const data = await res.json();

  const hasPendingProgress = data.courses?.some((course: CourseProgressItem) => course.progress_status === 'pending');
  if (!hasPendingProgress) saveTimedCache(COURSE_PROGRESS_CACHE_KEY, data);

  return data;
}

export function clearCourseProgressCache() {
  try {
    localStorage.removeItem(COURSE_PROGRESS_CACHE_KEY);
  } catch {
    // Không chặn luồng chính nếu localStorage lỗi.
  }
}

// ── Lưu tạm kết quả 1 lần nộp bài để ResultPage đọc lại (sống qua reload trong session) ──
export interface StoredAssessmentResult {
  submitResponse: AssessmentSubmitResponse;
  totalQuestionsAssigned: number;
  timeMinutes: number;
}

const RESULT_KEY_PREFIX = 'assessment_result:';

export function saveAssessmentResult(subjectId: string, data: StoredAssessmentResult) {
  sessionStorage.setItem(RESULT_KEY_PREFIX + subjectId, JSON.stringify(data));
}

export function loadAssessmentResult(subjectId: string): StoredAssessmentResult | null {
  const raw = sessionStorage.getItem(RESULT_KEY_PREFIX + subjectId);
  if (!raw) return null;
  try {
    return JSON.parse(raw) as StoredAssessmentResult;
  } catch {
    return null;
  }
}

// ── Định nghĩa kiểu dữ liệu và hàm gọi API lấy lịch sử bài thi ──
export interface ExamHistoryItem {
  id: string;
  examId: string;
  courseId: string; // Thêm trường courseId để phục vụ dẫn link kết quả
  examName: string;
  courseName: string;
  attemptNumber: number;
  status: string;
  score: number;
  totalQuestions: number;
  correctCount: number;
  accuracy: number;
  submittedAt: string;
  durationMs: number;
}

export async function fetchExamHistory(): Promise<ExamHistoryItem[]> {
  // Gọi tới endpoint Express backend
  const res = await fetch(`${BACKEND_URL}/courses/exams/attempts/history`, {
    credentials: 'include'
  });
  if (!res.ok) throw new Error(`Không tải được lịch sử làm bài (${res.status})`);
  return res.json();
}

export function clearExamHistoryCache(studentId?: string) {
  const prefix = studentId ? `${EXAM_HISTORY_CACHE_PREFIX}${studentId}` : EXAM_HISTORY_CACHE_PREFIX;
  clearCacheByPrefix(prefix);
}

// ── Định nghĩa kiểu dữ liệu và hàm lấy chi tiết một lượt làm bài ──
export interface ExamAttemptDetails {
  id: string;
  examId: string;
  courseId: string;
  examName: string;
  courseName: string;
  courseIcon: string;
  courseColor: string;
  attemptNumber: number;
  status: string;
  score: number;
  totalQuestions: number;
  correctCount: number;
  accuracy: number;
  answers: {
    question_id: string;
    topic_ids: string[];
    correct_option_ids: string[];
    selected_option_ids: string[];
    is_correct: boolean;
    response_time_ms: number;
  }[];
  startedAt: string;
  submittedAt: string;
  durationMs: number;
}

export async function fetchExamAttemptDetails(attemptId: string): Promise<ExamAttemptDetails> {
  const res = await fetch(`${BACKEND_URL}/courses/exams/attempts/${attemptId}`, {
    credentials: 'include'
  });
  if (!res.ok) throw new Error(`Không tải được chi tiết lượt làm bài (${res.status})`);
  return res.json();
}
// --- QUIZ API (Topic Level) ---

export interface TopicQuizQuestion {
  id: string;
  question: string;
  options: Record<string, string>;
  correct_option_ids: string[];
  explanation: string;
  difficulty: string;
  topics: string[];
}

export interface TopicQuizDistribution {
  requested: { easy: number; medium: number; hard: number };
  total: number;
  from_topic: number;
}

export interface TopicQuizResponse {
  topic_id: string;
  mastery_level: string;
  distribution: TopicQuizDistribution;
  questions: TopicQuizQuestion[];
}

export class TopicQuizCooldownError extends Error {
  cooldownUntil: string | null;
  retryAfterSeconds: number | null;

  constructor(message: string, cooldownUntil?: string | null, retryAfterSeconds?: number | null) {
    super(message);
    this.name = 'TopicQuizCooldownError';
    this.cooldownUntil = cooldownUntil || null;
    this.retryAfterSeconds = retryAfterSeconds ?? null;
  }
}

/**
 * Lấy tối đa 15 câu quiz cho một topic, được điều chỉnh theo năng lực BKT của học sinh.
 * Backend tự tra bảng user_topic_states để xác định mastery_level,
 * sau đó phân phối câu theo quy tắc: weak 12 easy + 3 medium,
 * average 12 medium + 3 hard, good trở lên 15 hard.
 */
export async function fetchTopicQuizQuestions(topicId: string): Promise<TopicQuizResponse> {
  const res = await fetch(`${BACKEND_URL}/courses/topics/${topicId}/quiz-questions`, {
    credentials: 'include',
  });
  if (!res.ok) {
    const data = await res.json().catch(() => null);
    if (res.status === 429 && data?.code === 'TOPIC_QUIZ_COOLDOWN') {
      throw new TopicQuizCooldownError(
        data.message || 'Bạn cần chờ trước khi làm lại quiz này.',
        data.cooldown_until,
        data.retry_after_seconds,
      );
    }
    throw new Error(data?.message || `Không tải được câu hỏi quiz (${res.status})`);
  }
  return res.json();
}

export const submitTopicQuiz = async (topicId: string, payload: any) => {
  const res = await fetch(`${BACKEND_URL}/courses/topics/${topicId}/quiz-submit`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    credentials: 'include',
    body: JSON.stringify(payload)
  });
  if (!res.ok) {
    const data = await res.json().catch(() => null);
    if (res.status === 429 && data?.code === 'TOPIC_QUIZ_COOLDOWN') {
      throw new TopicQuizCooldownError(
        data.message || 'Bạn cần chờ trước khi làm lại quiz này.',
        data.cooldown_until,
        data.retry_after_seconds,
      );
    }
    throw new Error(data?.message || `Lỗi khi nộp bài quiz (${res.status})`);
  }
  const data = await res.json();
  clearStudyPlanCache(data.student_id);
  clearCourseProgressCache();
  clearExamHistoryCache(data.student_id);
  return data;
};
