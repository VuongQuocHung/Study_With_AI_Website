const express = require('express');
const router = express.Router();
const controller = require('../controllers/course.controller');
const { requireAuth } = require('../middleware/auth.middleware');


router.get('/', controller.getCourses);
router.get('/enrollments/me', requireAuth, controller.getMyEnrollments);
router.get('/exams/attempts/history', requireAuth, controller.getExamHistory);
router.get('/exams/attempts/:attemptId', requireAuth, controller.getExamAttemptDetails);
router.get('/exams/:examId/questions', controller.getExamQuestions);
router.post('/exams/:examId/submit', requireAuth, controller.submitExam);
// FIXME: Route này bị lỗi do controller.recommendTopicToReview chưa được định nghĩa
// router.get('/:id/recommend-topic', requireAuth, controller.recommendTopicToReview);

// Lấy tối đa 15 câu quiz cho một topic theo năng lực BKT
router.get('/topics/:topicId/quiz-questions', requireAuth, controller.getTopicQuizQuestions);
// Nộp bài quiz topic
router.post('/topics/:topicId/quiz-submit', requireAuth, controller.submitTopicQuiz);

router.post('/topics/:topicId/quiz-submit-test', async (req, res) => {
  req.user = { id: 'sv_d7ydptd1' }; // Mock user ID based on screenshot (Nguyễn Văn An)
  await controller.submitTopicQuiz(req, res);
});

router.get('/debug-db', async (req, res) => {
  const mongoose = require('mongoose');
  try {
    const db = mongoose.connection.db;
    const byPrimary = await db.collection('questions').countDocuments({ primary_topic_id: 'heap' });
    const byTopicIds = await db.collection('questions').countDocuments({ topic_ids: 'heap' });
    const byRegexId = await db.collection('questions').countDocuments({ _id: /heap/i });
    
    const sample = await db.collection('questions').find({ _id: /heap/i }).project({ _id: 1, primary_topic_id: 1, topic_ids: 1, course_id: 1 }).limit(10).toArray();
    
    res.json({ byPrimary, byTopicIds, byRegexId, sample });
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

router.get('/debug-db-2', async (req, res) => {
  const mongoose = require('mongoose');
  try {
    const db = mongoose.connection.db;
    const allPrimary = await db.collection('questions').distinct('primary_topic_id');
    const allTopicIds = await db.collection('questions').distinct('topic_ids');
    
    res.json({ allPrimary, allTopicIds });
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

router.get('/debug-db-3', async (req, res) => {
  const mongoose = require('mongoose');
  try {
    const db = mongoose.connection.db;
    const countDsa = await db.collection('questions').countDocuments({ course_id: 'dsa' });
    const sampleIds = await db.collection('questions')
      .find({ primary_topic_id: 'heap' })
      .project({ _id: 1, primary_topic_id: 1 })
      .limit(5)
      .toArray();
    
    res.json({ countDsa, sampleIds });
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

router.get('/debug-db-4', async (req, res) => {
  const mongoose = require('mongoose');
  try {
    const db = mongoose.connection.db;
    const totalQuestions = await db.collection('questions').countDocuments({});
    res.json({ totalQuestions });
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

router.get('/debug-db-5', async (req, res) => {
  const mongoose = require('mongoose');
  try {
    const db = mongoose.connection.db;
    const totalAttempts = await db.collection('exam_attempts').countDocuments({});
    const attempts = await db.collection('exam_attempts').find({}).sort({ _id: -1 }).limit(5).toArray();
    res.json({ totalAttempts, attempts });
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

module.exports = router;
