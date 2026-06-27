const mongoose = require("mongoose");

const schema = new mongoose.Schema(
  {
    name: String,
    owner_id: mongoose.Schema.Types.ObjectId,
    is_published: {
      type: Boolean,
      default: true
    }
  },
  {
    timestamps: true // Tự động sinh ra trường createdAt và updatedAt
  }
);

const Course = mongoose.model('Course', schema, "courses");

module.exports = Course;
