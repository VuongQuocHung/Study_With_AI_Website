const mongoose = require("mongoose");

const schema = new mongoose.Schema(
  {
    user_id: mongoose.Schema.Types.ObjectId,
    topic_id: mongoose.Schema.Types.ObjectId,
    course_id: mongoose.Schema.Types.ObjectId,
    session_id: mongoose.Schema.Types.ObjectId,
    questions_total: Number,
    questions_correct: Number,
    accuracy: Number,
    avg_response_time_ms: Number,
    suggested_rating: Number,
    final_rating: Number, // 1=Again, 2=Hard, 3=Good, 4=Easy
    fsrs_before: Object, // { state, difficulty, stability }
    fsrs_after: Object, // { state, difficulty, stability, due_at, scheduled_days }
    started_at: Date,
    completed_at: Date
  },
  {
    timestamps: true
  }
);

const TopicReviewEvent = mongoose.model('TopicReviewEvent', schema, "topic_review_events");

module.exports = TopicReviewEvent;
