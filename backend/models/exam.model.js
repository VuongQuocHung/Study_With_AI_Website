const mongoose = require("mongoose");

const schema = new mongoose.Schema(
  {
    _id: String,
    course_id: String,
    name: String,
    type: String, // real | mock
    allow_multiple_attempts: {
      type: Boolean,
      default: false
    },
    time_limit_minutes: Number,
    exam_date: Date,
    question_ids: Array, // [String]
    topic_weights: Array, // [ { topic_id, weight } ]
    created_by: String
  },
  {
    timestamps: true,
    _id: false
  }
);

const Exam = mongoose.model('Exam', schema, "exams");

module.exports = Exam;
