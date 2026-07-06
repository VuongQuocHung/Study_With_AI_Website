const express = require('express');
const router = express.Router();
const controller = require('../controllers/course.controller');
const { requireAuth } = require('../middleware/auth.middleware');

router.get('/', controller.getCourses);
router.get('/enrollments/me', requireAuth, controller.getMyEnrollments);
router.get('/exams/attempts/history', controller.getExamHistory);
router.get('/exams/attempts/:attemptId', controller.getExamAttemptDetails);
router.get('/exams/:examId/questions', controller.getExamQuestions);
router.post('/exams/:examId/submit', requireAuth, controller.submitExam);

module.exports = router;
