const Course = require('../models/course.model');
const Topic = require('../models/topic.model');
const Exam = require('../models/exam.model');
const Question = require('../models/question.model');
const ExamAttempt = require('../models/examAttempt.model');

module.exports.getCourses = async (req, res) => {
  try {
    const courses = await Course.find({}).lean();
    
    const result = await Promise.all(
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

    res.json(result);
  } catch (error) {
    console.error(error);
    res.status(500).json({ message: "Lỗi server" });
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
    const { student_id, answers, duration_ms } = req.body; // answers: [ { question_id, selected } ], duration_ms: thời gian làm bài (ms)
    
    // 1. Tìm thông tin kỳ thi
    const exam = await Exam.findOne({ _id: examId }).lean();
    if (!exam) {
      return res.status(404).json({ message: "Không tìm thấy kỳ thi" });
    }
    
    // 2. Lấy toàn bộ câu hỏi của kỳ thi từ database để phục vụ chấm điểm
    const questions = await Question.find({ _id: { $in: exam.question_ids } }).lean();
    const questionsMap = new Map(questions.map(q => [q._id, q]));
    
    let correctCount = 0;
    const results = [];
    const topicStats = {}; // Dùng để thống kê số câu đúng/sai theo từng chủ đề (topic)
    
    // Chuyển mảng câu trả lời của học sinh thành Map để tìm kiếm nhanh
    const answersMap = new Map(answers.map(a => [a.question_id, a.selected]));
    
    // 3. Duyệt qua tất cả các câu hỏi của đề thi để so sánh đáp án
    for (const q of questions) {
      const selected = answersMap.get(q._id);
      
      // So sánh đáp án đã chọn với mảng đáp án đúng trong DB
      const isCorrect = selected ? q.correct_option_ids.includes(selected) : false;
      if (isCorrect) {
        correctCount++;
      }
      
      // Lưu lại kết quả chấm điểm từng câu
      results.push({
        question_id: q._id,
        topics: q.topic_ids || [],
        is_correct: isCorrect,
        correct_answer: q.correct_option_ids[0] || "",
        explanation: q.explanation || ""
      });
      
      // Thống kê đúng/sai theo từng topic thuộc câu hỏi
      const topics = q.topic_ids || [];
      for (const topicId of topics) {
        if (!topicStats[topicId]) {
          topicStats[topicId] = { correct: 0, total: 0 };
        }
        topicStats[topicId].total++;
        if (isCorrect) {
          topicStats[topicId].correct++;
        }
      }
    }
    
    // 4. Tính toán điểm số (tổng câu đúng / tổng số câu của đề)
    const score = correctCount / (exam.question_ids.length || 1);
    
    // 5. Cập nhật mức độ thành thạo (mastery level) theo từng chủ đề cho lượt làm bài này
    const updatedSkills = Object.entries(topicStats).map(([topicId, stat]) => {
      const accuracy = stat.correct / (stat.total || 1);
      let level = "Yếu";
      if (accuracy >= 0.8) level = "Thành thạo";
      else if (accuracy >= 0.6) level = "Tốt";
      else if (accuracy >= 0.4) level = "Trung bình";
      
      return {
        skill_id: topicId,
        p_mastery: accuracy,
        level: level,
        is_mastered: accuracy >= 0.8,
        attempts: stat.total,
        accuracy: accuracy,
        predict_correct: accuracy
      };
    });
    
    // 6. Truy vấn để tăng số lần làm bài (attempt_number) của học sinh với đề thi này
    const latestAttempt = await ExamAttempt.findOne({ exam_id: examId, user_id: student_id })
      .sort({ attempt_number: -1 })
      .lean();
    const nextAttemptNumber = latestAttempt ? (latestAttempt.attempt_number + 1) : 1;
    
    // 7. Lưu bản ghi lượt làm bài thi (ExamAttempt) mới vào MongoDB
    const attempt = new ExamAttempt({
      user_id: student_id,
      exam_id: examId,
      course_id: exam.course_id,
      attempt_number: nextAttemptNumber,
      status: "submitted",
      score: Math.round(score * 100) / 100,
      total_questions: exam.question_ids.length,
      correct_count: correctCount,
      accuracy: Math.round(score * 100) / 100,
      answers: questions.map(q => {
        const selected = answersMap.get(q._id);
        return {
          question_id: q._id,
          topic_ids: q.topic_ids || [],
          correct_option_ids: q.correct_option_ids || [],
          selected_option_ids: selected ? [selected] : [],
          is_correct: selected ? q.correct_option_ids.includes(selected) : false,
          response_time_ms: 0
        };
      }),
      // Tính toán thời gian thực tế (mặc định 30 phút nếu không truyền lên)
      started_at: new Date(Date.now() - (duration_ms || 30 * 60 * 1000)),
      submitted_at: new Date(),
      duration_ms: duration_ms || (30 * 60 * 1000)
    });
    
    await attempt.save();
    
    // 8. Trả về kết quả cho Frontend hiển thị ở ResultPage
    res.json({
      student_id,
      subject: exam.name,
      score: score,
      results: results,
      updated_skills: updatedSkills,
      weak_skills: updatedSkills.filter(sk => sk.p_mastery < 0.4).map(sk => sk.skill_id)
    });
  } catch (error) {
    console.error(error);
    res.status(500).json({ message: "Lỗi server" });
  }
};

// API lấy lịch sử làm bài thi của học sinh
module.exports.getExamHistory = async (req, res) => {
  try {
    const { student_id } = req.query;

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
    const examIds = [...new Set(attempts.map(a => a.exam_id))];
    const courseIds = [...new Set(attempts.map(a => a.course_id))];

    // Lấy song song dữ liệu Exams và Courses để tối ưu hiệu năng
    const [exams, courses] = await Promise.all([
      Exam.find({ _id: { $in: examIds } }).lean(),
      Course.find({ _id: { $in: courseIds } }).lean()
    ]);

    // Tạo Map để tra cứu nhanh hơn, tránh việc duyệt O(N^2)
    const examsMap = new Map(exams.map(e => [e._id, e]));
    const coursesMap = new Map(courses.map(c => [c._id, c]));

    // 3. Map thông tin tên kỳ thi và môn học vào từng lượt làm bài
    const formattedHistory = attempts.map(attempt => {
      const exam = examsMap.get(attempt.exam_id);
      const course = coursesMap.get(attempt.course_id);

      return {
        id: attempt._id,
        examId: attempt.exam_id,
        courseId: attempt.course_id, // Trả về courseId để Frontend chuyển hướng chính xác
        examName: exam ? exam.name : "Kỳ thi không xác định",
        courseName: course ? course.name : "Môn học không xác định",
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

    // Tìm lượt làm bài trong database
    const attempt = await ExamAttempt.findById(attemptId).lean();
    if (!attempt) {
      return res.status(404).json({ message: "Không tìm thấy chi tiết lượt làm bài" });
    }

    // Lấy thông tin môn học và kỳ thi để hiển thị tiêu đề/icon/color
    const [exam, course] = await Promise.all([
      Exam.findOne({ _id: attempt.exam_id }).lean(),
      Course.findOne({ _id: attempt.course_id }).lean()
    ]);

    res.json({
      id: attempt._id,
      examId: attempt.exam_id,
      courseId: attempt.course_id,
      examName: exam ? exam.name : "Kỳ thi không xác định",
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
