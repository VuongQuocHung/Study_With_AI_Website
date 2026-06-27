const mongoose = require("mongoose");

const schema = new mongoose.Schema(
  {
    course_id: mongoose.Schema.Types.ObjectId,
    topic_ids: Array, // [ObjectId]
    primary_topic_id: mongoose.Schema.Types.ObjectId,
    type: String, // single_choice | true_false | multiple_choice
    stem: String,
    options: Array, // [{ id, text }]
    correct_option_ids: Array, // [string]
    explanation: String,
    content_difficulty: String, // easy | medium | hard
    is_active: {
      type: Boolean,
      default: true
    },
    created_by: mongoose.Schema.Types.ObjectId
  },
  {
    timestamps: true
  }
);

const Question = mongoose.model('Question', schema, "questions");

module.exports = Question;
