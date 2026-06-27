const mongoose = require("mongoose");

const schema = new mongoose.Schema(
  {
    course_id: mongoose.Schema.Types.ObjectId,
    name: String,
    type: String, // real | mock
    allow_multiple_attempts: {
      type: Boolean,
      default: false
    },
    time_limit_minutes: Number,
    exam_date: Date,
    question_ids: Array, // [ObjectId]
    topic_weights: Array, // [ { topic_id, weight } ]
    created_by: mongoose.Schema.Types.ObjectId
  },
  {
    timestamps: true
  }
);

const Exam = mongoose.model('Exam', schema, "exams");

module.exports = Exam;
