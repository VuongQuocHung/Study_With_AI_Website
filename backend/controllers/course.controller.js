const mongoose = require('mongoose');
const Course = require('../models/course.model');
const Topic = require('../models/topic.model');
const Exam = require('../models/exam.model');
const Question = require('../models/question.model');
const QuizQuestion = require('../models/quizQuestion.model');
const ExamAttempt = require('../models/examAttempt.model');
const Enrollment = require('../models/enrollment.model');
const UserTopicState = require('../models/userTopicState.model');

const MASTERED_LEVELS = new Set(['very_good', 'excellent']);
const TOPIC_QUIZ_COOLDOWN_MINUTES = Number.parseInt(
  process.env.TOPIC_QUIZ_COOLDOWN_MINUTES
    || process.env.FSRS_TOPIC_REVIEW_COOLDOWN_MINUTES
    || '30',
  10
) || 30;

function getTopicQuizCooldownUntil(submittedAt) {
  const submittedTime = submittedAt ? new Date(submittedAt).getTime() : NaN;
  if (!Number.isFinite(submittedTime)) return null;
  return new Date(submittedTime + TOPIC_QUIZ_COOLDOWN_MINUTES * 60 * 1000);
}

async function getActiveTopicQuizCooldown(userId, topicId) {
  if (!userId || !topicId) return null;
  const latestAttempt = await ExamAttempt.findOne({
    user_id: userId,
    exam_id: `topic_quiz_${topicId}`,
    status: { $in: ['submitted', 'timed_out'] }
  })
    .sort({ submitted_at: -1, attempt_number: -1 })
    .lean();

  const cooldownUntil = getTopicQuizCooldownUntil(latestAttempt?.submitted_at);
  if (!cooldownUntil || cooldownUntil <= new Date()) return null;

  return {
    cooldownUntil,
    retryAfterSeconds: Math.max(1, Math.ceil((cooldownUntil.getTime() - Date.now()) / 1000))
  };
}

function sendTopicQuizCooldown(res, cooldown) {
  return res.status(429).json({
    code: 'TOPIC_QUIZ_COOLDOWN',
    message: `Bạn vừa hoàn thành quiz này. Vui lòng quay lại sau ${TOPIC_QUIZ_COOLDOWN_MINUTES} phút.`,
    cooldown_minutes: TOPIC_QUIZ_COOLDOWN_MINUTES,
    cooldown_until: cooldown.cooldownUntil.toISOString(),
    retry_after_seconds: cooldown.retryAfterSeconds
  });
}

async function syncEnrollmentSnapshot(userId, courseId) {
  const [states, topics] = await Promise.all([
    UserTopicState.find({ user_id: userId, course_id: courseId }).lean(),
    Topic.find({ course_id: courseId }).lean()
  ]);

  const topicNameById = new Map(topics.map(topic => [String(topic._id), topic.name]));
  const startedStates = states.filter(state => {
    const bkt = state.bkt || {};
    return Number(bkt.num_observations || 0) > 0 || bkt.p_know != null;
  });
  const masteredStates = startedStates.filter(state =>
    MASTERED_LEVELS.has((state.bkt || {}).mastery_level)
  );
  const topicsTotal = topics.length || startedStates.length;
  const avgPKnow = startedStates.length
    ? startedStates.reduce((sum, state) => sum + Number((state.bkt || {}).p_know || 0), 0) / startedStates.length
    : 0;
  const completionPercent = topicsTotal
    ? Math.round((masteredStates.length / topicsTotal) * 100)
    : 0;
  const now = new Date();
  const stateByTopicId = new Map(states.map(state => [String(state.topic_id), state]));
  const topicProgress = (topics.length
    ? topics.map(topic => ({ topic_id: String(topic._id), topic_name: topic.name }))
    : states.map(state => ({
        topic_id: String(state.topic_id),
        topic_name: String(state.topic_id)
      })))
    .map(topic => {
      const state = stateByTopicId.get(topic.topic_id);
      const bkt = state?.bkt || {};
      const isStarted = Number(bkt.num_observations || 0) > 0 || bkt.p_know != null;
      const masteryLevel = isStarted ? (bkt.mastery_level || 'weak') : 'not_started';

      return {
        topic_id: topic.topic_id,
        topic_name: topic.topic_name,
        status: isStarted ? 'started' : 'not_started',
        mastery_level: masteryLevel,
        p_know: isStarted
          ? Math.round(Number(bkt.p_know || 0) * 10000) / 10000
          : 0,
        is_mastered: MASTERED_LEVELS.has(masteryLevel)
      };
    });

  const scheduled = startedStates
    .filter(state => !MASTERED_LEVELS.has((state.bkt || {}).mastery_level))
    .map(state => ({
      topic_id: String(state.topic_id),
      topic_name: topicNameById.get(String(state.topic_id)) || String(state.topic_id),
      mastery_level: (state.bkt || {}).mastery_level || 'weak',
      p_know: Math.round(Number((state.bkt || {}).p_know || 0) * 10000) / 10000,
      due_at: (state.fsrs || {}).due_at || null
    }))
    .sort((a, b) => {
      const aDue = a.due_at ? new Date(a.due_at).getTime() : Number.MAX_SAFE_INTEGER;
      const bDue = b.due_at ? new Date(b.due_at).getTime() : Number.MAX_SAFE_INTEGER;
      return aDue - bDue || a.p_know - b.p_know;
    })
    .slice(0, 20);

  await Enrollment.updateOne(
    { user_id: userId, course_id: courseId },
    {
      $set: {
        progress: {
          topics_total: topicsTotal,
          topics_started: startedStates.length,
          topics_mastered: masteredStates.length,
          avg_p_know: Math.round(avgPKnow * 10000) / 10000,
          completion_percent: completionPercent,
          status: 'ready',
          computed_at: now
        },
        review_plan: {
          scheduled,
          generated_at: now
        },
        topic_progress: topicProgress
      }
    }
  );
}

async function markEnrollmentSyncFailed(userId, courseId) {
  await Enrollment.updateOne(
    { user_id: userId, course_id: courseId },
    { $set: { 'progress.status': 'failed' } }
  );
}

// Helper: tự động thử lại khi gặp lỗi mạng MongoDB
async function withRetry(fn, maxRetries = 3) {
  for (let attempt = 1; attempt <= maxRetries; attempt++) {
    try {
      return await fn();
    } catch (err) {
      const isNetworkError = err.name === 'MongoNetworkError' 
        || err.name === 'MongoNetworkTimeoutError'
        || err.message?.includes('ECONNRESET')
        || err.message?.includes('timed out');
      
      if (isNetworkError && attempt < maxRetries) {
        console.log(`[Retry ${attempt}/${maxRetries}] Lỗi mạng DB, thử lại sau ${attempt}s...`);
        await new Promise(r => setTimeout(r, attempt * 1000));
        continue;
      }
      throw err;
    }
  }
}

module.exports.getCourses = async (req, res) => {
  try {
    const result = await withRetry(async () => {
      const courses = await Course.find({}).lean();
      
      return Promise.all(
        courses.map(async (course) => {
          const topics = await Topic.find({ course_id: course._id }).lean();
          const exams = await Exam.find({ course_id: course._id }).lean();
          
          return {
            ...course,
            id: course._id,
            icon: course.icon || '📚',
            color: course.color || 'info',
            difficulty: course.difficulty || 'Trung bình',
            description: course.description || 'Mô tả chi tiết cho môn học này',
            topics: topics.map(t => t.name),
            exams: exams.map(e => ({
              id: e._id,
              name: e.name,
              questionCount: e.question_ids ? e.question_ids.length : 0,
              duration: e.time_limit_minutes || 0
            })),
            questionCount: exams.reduce((sum, e) => sum + (e.question_ids ? e.question_ids.length : 0), 0),
            duration: exams.reduce((sum, e) => sum + (e.time_limit_minutes || 0), 0)
          };
        })
      );
    });

    res.json(result);
  } catch (error) {
    console.error(error);
    res.status(500).json({ message: "Lỗi server" });
  }
};

module.exports.getMyEnrollments = async (req, res) => {
  try {
    const userId = req.user.id;
    let enrollments = await Enrollment.find({ user_id: userId, status: 'active' })
      .sort({ last_accessed_at: -1 })
      .lean();

    // Lazy backfill for enrollment documents created before snapshot statuses existed.
    const legacyEnrollments = enrollments.filter(enrollment => {
      const snapshotStatus = enrollment.progress?.status;
      return !snapshotStatus
        || (snapshotStatus === 'ready' && !Array.isArray(enrollment.topic_progress));
    });
    if (legacyEnrollments.length) {
      await Promise.all(
        legacyEnrollments.map(enrollment =>
          syncEnrollmentSnapshot(userId, enrollment.course_id)
        )
      );
      enrollments = await Enrollment.find({ user_id: userId, status: 'active' })
        .sort({ last_accessed_at: -1 })
        .lean();
    }
    const courseIds = enrollments.map(enrollment => enrollment.course_id);
    const courses = await Course.find({ _id: { $in: courseIds } }).lean();
    const courseById = new Map(courses.map(course => [String(course._id), course]));

    const items = enrollments.map(enrollment => {
      const course = courseById.get(String(enrollment.course_id)) || {};
      const progress = enrollment.progress || {};
      const reviewPlan = enrollment.review_plan || {};

      return {
        course_id: enrollment.course_id,
        name: course.name || enrollment.course_id,
        icon: course.icon || '📚',
        color: course.color || 'primary',
        mastered_count: Number(progress.topics_mastered || 0),
        total_count: Number(progress.topics_total || 0),
        topics_started: Number(progress.topics_started || 0),
        avg_p_know: Number(progress.avg_p_know || 0),
        progress: Number(progress.completion_percent || 0),
        progress_status: progress.status || 'pending',
        computed_at: progress.computed_at || null,
        review_tasks: Array.isArray(reviewPlan.scheduled) ? reviewPlan.scheduled : [],
        topics: Array.isArray(enrollment.topic_progress) ? enrollment.topic_progress : []
      };
    });

    const totalTopics = items.reduce((sum, item) => sum + item.total_count, 0);
    const totalMastered = items.reduce((sum, item) => sum + item.mastered_count, 0);

    return res.json({
      student_id: userId,
      summary: {
        total_courses: items.length,
        topics_mastered: totalMastered,
        topics_total: totalTopics,
        overall_progress: totalTopics ? Math.round((totalMastered / totalTopics) * 100) : 0
      },
      courses: items
    });
  } catch (error) {
    console.error('=== GET MY ENROLLMENTS ERROR ===', error);
    return res.status(500).json({ message: 'Không thể tải dữ liệu khóa học' });
  }
};

// API lấy danh sách câu hỏi thuộc về một kỳ thi cụ thể từ database
module.exports.getExamQuestions = async (req, res) => {
  try {
    const { examId } = req.params;
    
    // 1. Truy vấn thông tin kỳ thi dựa vào ID
    const exam = await Exam.findOne({ _id: examId }).lean();
    if (!exam) {
      return res.status(404).json({ message: "Không tìm thấy kỳ thi" });
    }
    
    // Nếu kỳ thi không chứa danh sách câu hỏi, trả về mảng rỗng
    if (!exam.question_ids || exam.question_ids.length === 0) {
      return res.json({ subject: exam.name, questions: [] });
    }
    
    // 2. Truy vấn danh sách câu hỏi từ database dựa trên mảng question_ids của kỳ thi
    const questions = await Question.find({ _id: { $in: exam.question_ids } }).lean();
    
    // 3. Định dạng lại cấu trúc câu hỏi để phù hợp với định dạng mà Frontend đang sử dụng
    const formattedQuestions = questions.map(q => {
      const optionsMap = {};
      if (Array.isArray(q.options)) {
        q.options.forEach(opt => {
          // Chuyển đổi từ mảng [{id: 'A', text: '...'}] thành object {A: '...'}
          optionsMap[opt.id] = opt.text;
        });
      }
      return {
        id: q._id,
        question: q.stem, // stem là nội dung câu hỏi trong database
        options: optionsMap,
        difficulty: q.content_difficulty || "medium",
        topics: q.topic_ids || []
      };
    });
    
    // 4. Trả về kết quả cho Frontend
    res.json({
      subject: exam.name,
      duration: exam.time_limit_minutes, // Thời gian làm bài thi (phút)
      questions: formattedQuestions
    });
  } catch (error) {
    console.error(error);
    res.status(500).json({ message: "Lỗi server" });
  }
};

// API nộp bài thi, chấm điểm và lưu kết quả lượt làm bài (attempt) vào database
module.exports.submitExam = async (req, res) => {
  try {
    const { examId } = req.params;
    const { answers, duration_ms } = req.body;
    const student_id = req.user.id;

    if (!Array.isArray(answers)) {
      return res.status(400).json({ message: "Danh sách câu trả lời không hợp lệ" });
    }

    // Wrap toàn bộ logic DB trong withRetry để tự động thử lại khi mạng lỗi
    const result = await withRetry(async () => {
      // 1. Tìm thông tin kỳ thi
      const exam = await Exam.findOne({ _id: examId }).lean();
      if (!exam) {
        const err = new Error("Không tìm thấy kỳ thi");
        err.statusCode = 404;
        throw err;
      }
      
      // 2. Lấy toàn bộ câu hỏi của kỳ thi từ database để phục vụ chấm điểm
      const questions = await Question.find({ _id: { $in: exam.question_ids } }).lean();
      
      let correctCount = 0;
      const results = [];
      const topicStats = {};
      
      const answersMap = new Map(answers.map(a => [a.question_id, a.selected]));
      
      // 3. Duyệt qua tất cả các câu hỏi của đề thi để so sánh đáp án
      for (const q of questions) {
        const selected = answersMap.get(q._id);
        const isCorrect = selected ? q.correct_option_ids.includes(selected) : false;
        if (isCorrect) correctCount++;
        
        results.push({
          question_id: q._id,
          topics: q.topic_ids || [],
          is_correct: isCorrect,
          correct_answer: q.correct_option_ids[0] || "",
          explanation: q.explanation || ""
        });
        
        const topics = q.topic_ids || [];
        for (const topicId of topics) {
          if (!topicStats[topicId]) topicStats[topicId] = { correct: 0, total: 0 };
          topicStats[topicId].total++;
          if (isCorrect) topicStats[topicId].correct++;
        }
      }
      
      // 4. Tính điểm
      const score = correctCount / (exam.question_ids.length || 1);
      
      // 5. Cập nhật mức độ thành thạo
      const updatedSkills = Object.entries(topicStats).map(([topicId, stat]) => {
        const accuracy = stat.correct / (stat.total || 1);
        let level = "Yếu";
        if (accuracy >= 0.8) level = "Thành thạo";
        else if (accuracy >= 0.6) level = "Tốt";
        else if (accuracy >= 0.4) level = "Trung bình";
        return {
          skill_id: topicId, p_mastery: accuracy, level,
          is_mastered: accuracy >= 0.8, attempts: stat.total,
          accuracy, predict_correct: accuracy
        };
      });
      
      // 6. Lấy attempt number
      let attempt;
      const topicsTotal = await Topic.countDocuments({ course_id: exam.course_id });

      // Lưu bài làm và ghi danh trong cùng transaction để tránh dữ liệu dở dang.
      await mongoose.connection.transaction(async (session) => {
        const latestAttempt = await ExamAttempt.findOne({ exam_id: examId, user_id: student_id })
          .sort({ attempt_number: -1 })
          .session(session)
          .lean();
        const nextAttemptNumber = latestAttempt ? (latestAttempt.attempt_number + 1) : 1;

        attempt = new ExamAttempt({
          user_id: student_id, exam_id: examId, course_id: exam.course_id,
          attempt_number: nextAttemptNumber, status: "submitted",
          score: Math.round(score * 100) / 100,
          total_questions: exam.question_ids.length, correct_count: correctCount,
          accuracy: Math.round(score * 100) / 100,
          answers: questions.map(q => {
            const selected = answersMap.get(q._id);
            return {
              question_id: q._id, topic_ids: q.topic_ids || [],
              correct_option_ids: q.correct_option_ids || [],
              selected_option_ids: selected ? [selected] : [],
              is_correct: selected ? q.correct_option_ids.includes(selected) : false,
              response_time_ms: 0
            };
          }),
          started_at: new Date(Date.now() - (duration_ms || 30 * 60 * 1000)),
          submitted_at: new Date(),
          duration_ms: duration_ms || (30 * 60 * 1000)
        });

        await attempt.save({ session });

        const now = new Date();
        await Enrollment.findOneAndUpdate(
          { user_id: student_id, course_id: exam.course_id },
          {
            $set: {
              status: 'active',
              last_accessed_at: now,
              'progress.status': 'pending'
            },
            $setOnInsert: {
              role_in_course: 'student',
              enrolled_at: now,
              'progress.topics_total': topicsTotal,
              'progress.topics_started': 0,
              'progress.topics_mastered': 0,
              'progress.avg_p_know': 0,
              'progress.completion_percent': 0,
              'progress.computed_at': null,
              review_plan: { scheduled: [], generated_at: null }
            }
          },
          { upsert: true, new: true, setDefaultsOnInsert: true, session }
        );
      });
      
      return {
        _attemptId: attempt._id, // Dùng cho fire-and-forget BKT/FSRS
        student_id, course_id: exam.course_id, subject: exam.name, score, results, updated_skills: updatedSkills,
        weak_skills: updatedSkills.filter(sk => sk.p_mastery < 0.4).map(sk => sk.skill_id)
      };
    });

    // Nếu withRetry thành công, trả kết quả cho Frontend ngay
    res.json(result);

    // ── Fire-and-forget: gọi AI Service chạy BKT + FSRS (không chặn response) ──
    const AI_SERVICE = process.env.AI_SERVICE_URL || 'http://localhost:8001';

    void (async () => {
      try {
        // Bước 1: BKT ghi state chi tiết theo topic.
        const bktResponse = await fetch(
          `${AI_SERVICE}/api/v1/bkt/exam-attempts/${result._attemptId}/process`,
          { method: 'POST', headers: { 'Content-Type': 'application/json' } }
        );
        if (!bktResponse.ok) throw new Error(`BKT HTTP ${bktResponse.status}`);
        const bktResult = await bktResponse.json();
        console.log(`[AI] BKT processed: ${bktResult.updated_topics?.length || 0} topics updated`);

        // Bước 2: FSRS khởi tạo lịch ôn. Lỗi FSRS không chặn việc chốt progress BKT.
        try {
          const fsrsResponse = await fetch(`${AI_SERVICE}/api/v1/fsrs/initialize-from-bkt`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              user_id: result.student_id,
              course_id: result.course_id
            })
          });
          if (!fsrsResponse.ok) throw new Error(`FSRS HTTP ${fsrsResponse.status}`);
          const fsrsResult = await fsrsResponse.json();
          console.log(`[AI] FSRS initialized: ${fsrsResult.initialized_topics?.length || 0} topics scheduled`);
        } catch (fsrsError) {
          console.error('[AI] FSRS initialization failed:', fsrsError.message);
        }

        // Bước 3: materialize snapshot cho Home/Dashboard đọc từ enrollments.
        await syncEnrollmentSnapshot(result.student_id, result.course_id);
        console.log(`[Enrollment] Snapshot updated for ${result.student_id}/${result.course_id}`);
      } catch (error) {
        console.error('[AI] BKT/enrollment sync failed:', error.message);
        try {
          await markEnrollmentSyncFailed(result.student_id, result.course_id);
        } catch (markError) {
          console.error('[Enrollment] Could not mark sync failure:', markError.message);
        }
      }
    })();
  } catch (error) {
    if (error.statusCode === 404) {
      return res.status(404).json({ message: error.message });
    }
    console.error('=== LỖI SUBMIT EXAM ===');
    console.error('Name:', error.name);
    console.error('Message:', error.message);
    res.status(500).json({ message: "Lỗi server", error: error.message });
  }
};

// API lấy lịch sử làm bài thi của học sinh
module.exports.getExamHistory = async (req, res) => {
  try {
    const student_id = req.user?.id;

    // Kiểm tra xem đầu vào có student_id không
    if (!student_id) {
      return res.status(400).json({ message: "Thiếu student_id" });
    }

    // 1. Tìm tất cả các lượt làm bài của học sinh này, xếp mới nhất lên đầu
    const attempts = await ExamAttempt.find({ user_id: student_id })
      .sort({ submitted_at: -1 })
      .lean();

    // Nếu học sinh chưa từng làm bài thi nào, trả về mảng rỗng
    if (!attempts || attempts.length === 0) {
      return res.json([]);
    }

    // 2. Lấy danh sách ID kỳ thi và môn học từ các lượt làm bài để truy vấn tên hiển thị
    const examIds = [...new Set(attempts.map(a => a.exam_id).filter(id => !String(id).startsWith('topic_quiz_')))];
    const topicQuizIds = [...new Set(attempts
      .map(a => String(a.exam_id || ''))
      .filter(id => id.startsWith('topic_quiz_'))
      .map(id => id.replace('topic_quiz_', ''))
    )];
    const courseIds = [...new Set(attempts.map(a => a.course_id))];

    // Lấy song song dữ liệu Exams và Courses để tối ưu hiệu năng
    const [exams, courses, topics] = await Promise.all([
      Exam.find({ _id: { $in: examIds } }).lean(),
      Course.find({ _id: { $in: courseIds } }).lean(),
      Topic.find({ _id: { $in: topicQuizIds } }).lean()
    ]);

    // Tạo Map để tra cứu nhanh hơn, tránh việc duyệt O(N^2)
    const examsMap = new Map(exams.map(e => [e._id, e]));
    const coursesMap = new Map(courses.map(c => [c._id, c]));
    const topicsMap = new Map(topics.map(t => [t._id, t]));

    // 3. Map thông tin tên kỳ thi và môn học vào từng lượt làm bài
    const formattedHistory = attempts.map(attempt => {
      const examId = String(attempt.exam_id || '');
      const topicQuizId = examId.startsWith('topic_quiz_') ? examId.replace('topic_quiz_', '') : null;
      const exam = examsMap.get(attempt.exam_id);
      const topic = topicQuizId ? topicsMap.get(topicQuizId) : null;
      const course = coursesMap.get(attempt.course_id);

      return {
        id: attempt._id,
        examId: attempt.exam_id,
        courseId: attempt.course_id, // Trả về courseId để Frontend chuyển hướng chính xác
        courseName: course ? course.name : "Môn học không xác định",
        examName: exam ? exam.name : (topic ? `Quiz: ${topic.name}` : "Kỳ thi không xác định"),
        attemptNumber: attempt.attempt_number,
        status: attempt.status,
        score: attempt.score,
        totalQuestions: attempt.total_questions,
        correctCount: attempt.correct_count,
        accuracy: attempt.accuracy,
        submittedAt: attempt.submitted_at,
        durationMs: attempt.duration_ms
      };
    });

    res.json(formattedHistory);
  } catch (error) {
    console.error("Lỗi khi lấy lịch sử bài thi:", error);
    res.status(500).json({ message: "Lỗi server" });
  }
};

// API lấy chi tiết một lượt làm bài thi cụ thể theo ID
module.exports.getExamAttemptDetails = async (req, res) => {
  try {
    const { attemptId } = req.params;
    const userId = req.user?.id;

    // Tìm lượt làm bài trong database
    const attempt = await ExamAttempt.findById(attemptId).lean();
    if (!attempt) {
      return res.status(404).json({ message: "Không tìm thấy chi tiết lượt làm bài" });
    }
    if (userId && attempt.user_id !== userId) {
      return res.status(403).json({ message: "Bạn không có quyền xem lượt làm bài này" });
    }

    // Lấy thông tin môn học và kỳ thi để hiển thị tiêu đề/icon/color
    const examId = String(attempt.exam_id || '');
    const topicQuizId = examId.startsWith('topic_quiz_') ? examId.replace('topic_quiz_', '') : null;
    const [exam, course, topic] = await Promise.all([
      Exam.findOne({ _id: attempt.exam_id }).lean(),
      Course.findOne({ _id: attempt.course_id }).lean(),
      topicQuizId ? Topic.findOne({ _id: topicQuizId }).lean() : null
    ]);

    res.json({
      id: attempt._id,
      examId: attempt.exam_id,
      courseId: attempt.course_id,
      examName: exam ? exam.name : (topic ? `Quiz: ${topic.name}` : "Kỳ thi không xác định"),
      courseName: course ? course.name : "Môn học không xác định",
      courseIcon: course ? (course.icon || "📝") : "📝",
      courseColor: course ? (course.color || "primary") : "primary",
      attemptNumber: attempt.attempt_number,
      status: attempt.status,
      score: attempt.score,
      totalQuestions: attempt.total_questions,
      correctCount: attempt.correct_count,
      accuracy: attempt.accuracy,
      answers: attempt.answers || [],
      startedAt: attempt.started_at,
      submittedAt: attempt.submitted_at,
      durationMs: attempt.duration_ms
    });
  } catch (error) {
    console.error("Lỗi khi lấy chi tiết lượt làm bài:", error);
    res.status(500).json({ message: "Lỗi server" });
  }
};

// --- QUIZ THEO NĂNG LỰC ---
const QUIZ_TOTAL = 15;
const QUIZ_DISTRIBUTION = {
  weak:      { easy: 12, medium: 3,  hard: 0 },
  average:   { easy: 0,  medium: 12, hard: 3 },
  good:      { easy: 0,  medium: 0,  hard: 15 },
  very_good: { easy: 0,  medium: 0,  hard: 15 },
  excellent: { easy: 0,  medium: 0,  hard: 15 },
};

function quizAccuracyToFsrsRating(accuracy) {
  const value = Number(accuracy) || 0;
  if (value < 0.4) return 'again';
  if (value < 0.6) return 'hard';
  if (value < 0.85) return 'good';
  return 'easy';
}

function sampleN(arr, n) {
  if (!arr || arr.length === 0 || n <= 0) return [];
  if (arr.length <= n) return [...arr];
  const shuffled = [...arr];
  for (let i = shuffled.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [shuffled[i], shuffled[j]] = [shuffled[j], shuffled[i]];
  }
  return shuffled.slice(0, n);
}

function shuffleInPlace(arr) {
  for (let i = arr.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [arr[i], arr[j]] = [arr[j], arr[i]];
  }
}

module.exports.getTopicQuizQuestions = async (req, res) => {
  try {
    const { topicId } = req.params;
    const userId = req.user?.id || req.user?._id || req.user?.userId || req.user?.student_id || req.user?.sub || (typeof req.user === 'string' ? req.user : null);

    const activeCooldown = await getActiveTopicQuizCooldown(userId, topicId);
    if (activeCooldown) return sendTopicQuizCooldown(res, activeCooldown);

    let masteryLevel = 'weak';
    if (userId) {
      const topicState = await UserTopicState.findOne({ user_id: userId, topic_id: topicId }).lean();
      if (topicState?.bkt?.mastery_level) {
        masteryLevel = topicState.bkt.mastery_level;
      }
    }

    const dist = QUIZ_DISTRIBUTION[masteryLevel] || QUIZ_DISTRIBUTION.weak;

    // Sử dụng RAW query để lấy pool câu hỏi theo topic (tránh lỗi Mongoose filter)
    const topicQuestions = await QuizQuestion.collection
      .find({ 
        primary_topic_id: topicId 
      })
      .toArray();

    const topicPool = { 
      easy: [], 
      medium: [], 
      hard: [] 
    };
    for (const q of topicQuestions) {
      const diff = q.content_difficulty || 'easy';
      if (topicPool[diff]) topicPool[diff].push(q);
    }

    let selected = [];

    for (const diff of ['easy', 'medium', 'hard']) {
      const want = dist[diff] || 0;
      if (want <= 0) continue;
      const sampled = sampleN(topicPool[diff], want);
      selected.push(...sampled);
    }

    // Nếu ngân hàng câu hỏi thiếu một mức độ khó, không bù bằng mức khác để giữ đúng phân bổ.
    selected = selected.slice(0, QUIZ_TOTAL);
    shuffleInPlace(selected);

    const formattedQuestions = selected.map((q) => {
      const optionsMap = {};
      if (Array.isArray(q.options)) {
        q.options.forEach((opt) => { optionsMap[opt.id] = opt.text; });
      }
      return {
        id: q._id,
        question: q.stem,
        options: optionsMap,
        correct_option_ids: q.correct_option_ids || [],
        explanation: q.explanation || '',
        difficulty: q.content_difficulty || 'easy',
        topics: q.topic_ids || [],
      };
    });

    return res.json({
      topic_id: topicId,
      mastery_level: masteryLevel,
      distribution: {
        requested: dist,
        total: formattedQuestions.length,
        from_topic: topicQuestions.length,
      },
      questions: formattedQuestions,
    });
  } catch (error) {
    console.error('=== LỖI GET TOPIC QUIZ QUESTIONS ===', error);
    return res.status(500).json({ message: 'Lỗi server khi lấy câu hỏi quiz' });
  }
};

module.exports.submitTopicQuiz = async (req, res) => {
  try {
    const { topicId } = req.params;
    const userId = req.user?.id || req.user?._id || req.user?.userId || req.user?.student_id || req.user?.sub || (typeof req.user === 'string' ? req.user : null);
    if (!userId){
      return res.status(401).json({ 
                message: 'Unauthorized, missing user id in token payload' 
              });
    }

    const {
      courseId,
      sessionId,
      answers, // { question_id, topic_ids, correct_option_ids, selected_option_ids, is_correct, response_time_ms }
      startedAt,
      durationMs
    } = req.body;

    if (!Array.isArray(answers) || answers.length === 0) {
      return res.status(400).json({ message: 'Danh sach cau tra loi khong hop le' });
    }

    const activeCooldown = await getActiveTopicQuizCooldown(userId, topicId);
    if (activeCooldown) return sendTopicQuizCooldown(res, activeCooldown);

    const result = await withRetry(async () => {
      const questionIds = [...new Set(answers
        .map(answer => answer?.question_id)
        .filter(Boolean)
        .map(String))];

      if (questionIds.length === 0) {
        const err = new Error('Danh sach cau tra loi khong hop le');
        err.statusCode = 400;
        throw err;
      }

      const [topic, questions] = await Promise.all([
        Topic.findOne({ _id: topicId }).lean(),
        QuizQuestion.find({ _id: { $in: questionIds } }).lean()
      ]);

      if (!questions.length) {
        const err = new Error('Khong tim thay cau hoi quiz de cham diem');
        err.statusCode = 404;
        throw err;
      }

      const questionById = new Map(questions.map(question => [String(question._id), question]));
      const submittedAnswers = answers.filter(answer => questionById.has(String(answer?.question_id)));
      const selectedByQuestionId = new Map(submittedAnswers.map(answer => {
        const selectedOptionIds = Array.isArray(answer.selected_option_ids)
          ? answer.selected_option_ids
          : (answer.selected ? [answer.selected] : []);
        return [String(answer.question_id), selectedOptionIds.map(String)];
      }));
      const answerByQuestionId = new Map(submittedAnswers.map(answer => [String(answer.question_id), answer]));

      let correctCount = 0;
      const topicStats = {};
      const gradedAnswers = [];
      const results = [];

      for (const questionId of questionIds) {
        const question = questionById.get(String(questionId));
        if (!question) continue;

        const selectedOptionIds = selectedByQuestionId.get(String(questionId)) || [];
        const correctOptionIds = (question.correct_option_ids || []).map(String);
        const selectedSet = new Set(selectedOptionIds);
        const isCorrect = selectedSet.size === correctOptionIds.length
          && correctOptionIds.every(optionId => selectedSet.has(optionId));

        if (isCorrect) correctCount++;

        const topicIds = question.topic_ids?.length
          ? question.topic_ids
          : [question.primary_topic_id || topicId].filter(Boolean);
        const submittedAnswer = answerByQuestionId.get(String(questionId));

        gradedAnswers.push({
          question_id: question._id,
          topic_ids: topicIds,
          correct_option_ids: correctOptionIds,
          selected_option_ids: selectedOptionIds,
          is_correct: isCorrect,
          response_time_ms: Number(submittedAnswer?.response_time_ms || 0)
        });

        results.push({
          question_id: question._id,
          topics: topicIds,
          is_correct: isCorrect,
          correct_answer: correctOptionIds[0] || '',
          explanation: question.explanation || ''
        });

        for (const statTopicId of topicIds) {
          if (!topicStats[statTopicId]) topicStats[statTopicId] = { correct: 0, total: 0 };
          topicStats[statTopicId].total++;
          if (isCorrect) topicStats[statTopicId].correct++;
        }
      }

      const totalQuestions = gradedAnswers.length;
      const score = correctCount / (totalQuestions || 1);
      const resolvedCourseId = topic?.course_id || questions.find(q => q.course_id)?.course_id || courseId || 'unknown';
      const quizExamId = `topic_quiz_${topicId}`;

      const updatedSkills = Object.entries(topicStats).map(([statTopicId, stat]) => {
        const accuracy = stat.correct / (stat.total || 1);
        let level = "Yếu";
        if (accuracy >= 0.8) level = "Thành thạo";
        else if (accuracy >= 0.6) level = "Tốt";
        else if (accuracy >= 0.4) level = "Trung bình";
        return {
          skill_id: statTopicId,
          p_mastery: accuracy,
          level,
          is_mastered: accuracy >= 0.8,
          attempts: stat.total,
          accuracy,
          predict_correct: accuracy
        };
      });

      let attempt;

      await mongoose.connection.transaction(async (session) => {
        const latestAttempt = await ExamAttempt.findOne({ exam_id: quizExamId, user_id: userId })
          .sort({ attempt_number: -1 })
          .session(session)
          .lean();
        const nextAttemptNumber = latestAttempt ? latestAttempt.attempt_number + 1 : 1;

        attempt = new ExamAttempt({
          user_id: userId,
          exam_id: quizExamId,
          course_id: resolvedCourseId,
          attempt_number: nextAttemptNumber,
          status: 'submitted',
          score: Math.round(score * 100) / 100,
          total_questions: totalQuestions,
          correct_count: correctCount,
          accuracy: Math.round(score * 100) / 100,
          answers: gradedAnswers,
          started_at: startedAt
            ? new Date(startedAt)
            : new Date(Date.now() - (durationMs || 60 * 60 * 1000)),
          submitted_at: new Date(),
          duration_ms: durationMs || 60 * 60 * 1000
        });

        await attempt.save({ session });
      });

      return {
        _attemptId: attempt._id,
        attemptId: attempt._id,
        quiz_cooldown_until: getTopicQuizCooldownUntil(attempt.submitted_at)?.toISOString() || null,
        student_id: userId,
        course_id: resolvedCourseId,
        subject: topic?.name || topicId,
        score,
        total_questions: totalQuestions,
        correct_count: correctCount,
        results,
        updated_skills: updatedSkills,
        weak_skills: updatedSkills.filter(skill => skill.p_mastery < 0.4).map(skill => skill.skill_id)
      };
    });

    const aiSync = {
      bkt: false,
      fsrs: false,
      fsrsReview: false,
      enrollment: false,
      session: false
    };

    if (result.course_id !== 'unknown') {
      const AI_SERVICE = process.env.AI_SERVICE_URL || 'http://localhost:8001';
      const reviewedAt = new Date().toISOString();
      const fsrsRating = quizAccuracyToFsrsRating(result.score);

      try {
        const syncSignal = typeof AbortSignal !== 'undefined' && typeof AbortSignal.timeout === 'function'
          ? AbortSignal.timeout(15000)
          : undefined;

        const bktResponse = await fetch(
          `${AI_SERVICE}/api/v1/bkt/exam-attempts/${result._attemptId}/process`,
          { method: 'POST', headers: { 'Content-Type': 'application/json' }, signal: syncSignal }
        );
        if (!bktResponse.ok) throw new Error(`BKT HTTP ${bktResponse.status}`);
        const bktData = await bktResponse.json();
        result.bkt_updated_topics = Array.isArray(bktData.updated_topics) ? bktData.updated_topics : [];
        if (result.bkt_updated_topics.length) {
          result.updated_skills = result.bkt_updated_topics.map((topic) => ({
            skill_id: topic.topic_id,
            p_mastery: topic.p_know,
            level: topic.mastery_level,
            mastery_level: topic.mastery_level,
            is_mastered: ['very_good', 'excellent'].includes(topic.mastery_level),
            attempts: topic.num_observations,
            accuracy: topic.num_observations
              ? Number(topic.correct_observations || 0) / Number(topic.num_observations)
              : 0,
            predict_correct: topic.p_know
          }));
          result.weak_skills = result.updated_skills
            .filter(skill => skill.p_mastery < 0.4)
            .map(skill => skill.skill_id);
        }
        aiSync.bkt = true;

        try {
          const fsrsResponse = await fetch(`${AI_SERVICE}/api/v1/fsrs/initialize-from-bkt`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              user_id: result.student_id,
              course_id: result.course_id
            }),
            signal: syncSignal
          });
          if (!fsrsResponse.ok) throw new Error(`FSRS HTTP ${fsrsResponse.status}`);
          aiSync.fsrs = true;
        } catch (error) {
          console.error('[AI] Topic quiz FSRS sync failed:', error.message);
        }

        try {
          if (sessionId) {
            const completeResponse = await fetch(
              `${AI_SERVICE}/api/v1/fsrs/study-session/${sessionId}/items/${topicId}/complete`,
              {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ rating: fsrsRating, reviewed_at: reviewedAt }),
                signal: syncSignal
              }
            );
            if (!completeResponse.ok) throw new Error(`Study session HTTP ${completeResponse.status}`);
            aiSync.session = true;
            aiSync.fsrsReview = true;
          } else {
            const reviewResponse = await fetch(`${AI_SERVICE}/api/v1/fsrs/review`, {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({
                user_id: result.student_id,
                course_id: result.course_id,
                topic_id: topicId,
                rating: fsrsRating,
                reviewed_at: reviewedAt
              }),
              signal: syncSignal
            });
            if (!reviewResponse.ok) throw new Error(`FSRS review HTTP ${reviewResponse.status}`);
            aiSync.fsrsReview = true;
          }
        } catch (error) {
          console.error('[AI] Topic quiz FSRS review sync failed:', error.message);
        }

        try {
          await syncEnrollmentSnapshot(result.student_id, result.course_id);
          aiSync.enrollment = true;
        } catch (error) {
          console.error('[Enrollment] Topic quiz snapshot sync failed:', error.message);
        }
      } catch (error) {
        console.error('[AI] Topic quiz BKT sync failed:', error.message);
      }
    }

    res.json({
      message: 'Da luu ket qua',
      aiSync,
      fsrs_rating: result.course_id !== 'unknown' ? quizAccuracyToFsrsRating(result.score) : null,
      ...result
    });

    return;

  } catch (error) {
    console.error('Lỗi khi submit topic quiz:', error);
    res.status(500).json({ 
      message: 'Lỗi server khi lưu bài thi' 
    });
  }
};
