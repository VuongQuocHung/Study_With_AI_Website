const mongoose = require("mongoose");

const schema = new mongoose.Schema(
  {
    user_id: String,
    course_id: String,
    mode: String, // due_review | weak_topics | mock_exam
    topic_ids_covered: Array, // [String]
    started_at: Date,
    ended_at: Date
  },
  {
    timestamps: true
  }
);

const StudySession = mongoose.model('StudySession', schema, "study_sessions");

module.exports = StudySession;
