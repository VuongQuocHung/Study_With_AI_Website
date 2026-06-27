const mongoose = require("mongoose");

const schema = new mongoose.Schema(
  {
    user_id: mongoose.Schema.Types.ObjectId,
    course_id: mongoose.Schema.Types.ObjectId,
    mode: String, // due_review | weak_topics | mock_exam
    topic_ids_covered: Array, // [ObjectId]
    started_at: Date,
    ended_at: Date
  },
  {
    timestamps: true
  }
);

const StudySession = mongoose.model('StudySession', schema, "study_sessions");

module.exports = StudySession;
