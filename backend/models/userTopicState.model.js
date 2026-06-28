const mongoose = require("mongoose");

const schema = new mongoose.Schema(
  {
    user_id: String,
    topic_id: String,
    course_id: String,
    bkt: Object, // { p_know, mastery_level, p_init, p_transit, p_slip, p_guess, num_observations }
    
    fsrs: Object, // { state, difficulty, stability, retrievability, reps, lapses, scheduled_days, elapsed_days, last_review_at, due_at }
    is_review_optional: Boolean
  },
  {
    timestamps: true
  }
);

schema.index({ user_id: 1, topic_id: 1 }, { unique: true });

const UserTopicState = mongoose.model('UserTopicState', schema, "users_topic_states");

module.exports = UserTopicState;
