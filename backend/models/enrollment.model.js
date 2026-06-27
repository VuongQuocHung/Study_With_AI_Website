const mongoose = require("mongoose");

const schema = new mongoose.Schema(
  {
    user_id: mongoose.Schema.Types.ObjectId,
    course_id: mongoose.Schema.Types.ObjectId,
    role_in_course: String, // student | ta
    status: String, // active | dropped
    enrolled_at: Date,
    last_accessed_at: Date,
    progress: Object // { topics_total, topics_started, topics_mastered, avg_p_know, completion_percent, computed_at }
  },
  {
    timestamps: true
  }
);

// Index
schema.index({ user_id: 1, course_id: 1 }, { unique: true });

const Enrollment = mongoose.model('Enrollment', schema, "enrollments");

module.exports = Enrollment;
