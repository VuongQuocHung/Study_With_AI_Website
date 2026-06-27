const Course = require('../models/course.model');
const Topic = require('../models/topic.model');
const Exam = require('../models/exam.model');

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
