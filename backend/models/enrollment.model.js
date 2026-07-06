const mongoose = require("mongoose");

const schema = new mongoose.Schema(
  {
    user_id: String,
    course_id: String,
    role_in_course: String, // student | ta
    status: String, // active | dropped
    enrolled_at: Date,
    last_accessed_at: Date,
    progress: Object, // Aggregate snapshot used by Home/Dashboard
    review_plan: Object, // { scheduled: [...], generated_at }
    topic_progress: Array // Per-topic snapshot for expandable course cards
  },
  {
    timestamps: true
  }
);

// Index
schema.index({ user_id: 1, course_id: 1 }, { unique: true });

const Enrollment = mongoose.model('Enrollment', schema, "enrollments");

module.exports = Enrollment;
