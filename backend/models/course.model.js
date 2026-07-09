const mongoose = require("mongoose");

const schema = new mongoose.Schema(
  {
    _id: String,
    name: String,
    icon: String,
    color: String,
    owner_id: String,
    is_published: {
      type: Boolean,
      default: true
    }
  },
  {
    timestamps: true,
    _id: false // Không tự động sinh ObjectId nếu chúng ta truyền _id là String
  }
);

const Course = mongoose.model('Course', schema, "courses");

module.exports = Course;
