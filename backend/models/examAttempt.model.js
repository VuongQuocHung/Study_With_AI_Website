const mongoose = require("mongoose");

const schema = new mongoose.Schema(
  {
    user_id: mongoose.Schema.Types.ObjectId,
    exam_id: mongoose.Schema.Types.ObjectId,
    course_id: mongoose.Schema.Types.ObjectId,
    attempt_number: Number,
    status: String, // in_progress | submitted | timed_out
    score: Number,
    total_questions: Number,
    correct_count: Number,
    accuracy: Number,
    answers: Array, // [ { question_id, topic_ids, correct_option_ids, selected_option_ids, is_correct, response_time_ms } ]
    started_at: Date,
    submitted_at: Date,
    duration_ms: Number
  },
  {
    timestamps: true
  }
);

const ExamAttempt = mongoose.model('ExamAttempt', schema, "exam_attempts");

module.exports = ExamAttempt;
