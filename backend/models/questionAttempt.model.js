const mongoose = require("mongoose");

const schema = new mongoose.Schema(
  {
    user_id: mongoose.Schema.Types.ObjectId,
    question_id: mongoose.Schema.Types.ObjectId,
    topic_ids: Array, // [ObjectId]
    course_id: mongoose.Schema.Types.ObjectId,
    topic_review_event_id: mongoose.Schema.Types.ObjectId,
    is_correct: Boolean,
    selected_option_ids: Array, // [string]
    response_time_ms: Number,
    bkt_updates: Array, // [{ topic_id, p_know_before, p_know_after }]
    answered_at: Date
  },
  {
    timestamps: true
  }
);

schema.index({ user_id: 1, answered_at: -1 });
schema.index({ topic_review_event_id: 1 });
schema.index({ question_id: 1 });

const QuestionAttempt = mongoose.model('QuestionAttempt', schema, "question_attempts");

module.exports = QuestionAttempt;
