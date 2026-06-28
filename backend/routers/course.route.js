const express = require('express');
const router = express.Router();
const controller = require('../controllers/course.controller');

router.get('/', controller.getCourses);
router.get('/exams/attempts/history', controller.getExamHistory);
router.get('/exams/attempts/:attemptId', controller.getExamAttemptDetails);
router.get('/exams/:examId/questions', controller.getExamQuestions);
router.post('/exams/:examId/submit', controller.submitExam);

module.exports = router;
