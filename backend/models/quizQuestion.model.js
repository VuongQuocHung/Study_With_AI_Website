const mongoose = require("mongoose");

const schema = new mongoose.Schema(
  {
    _id: String,
    course_id: String,
    topic_ids: Array, // [String]
    primary_topic_id: String,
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
    created_by: String
  },
  {
    timestamps: true,
    _id: false
  }
);

const QuizQuestion = mongoose.model('QuizQuestion', schema, "quiz_questions");

module.exports = QuizQuestion;