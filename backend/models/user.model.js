const mongoose = require("mongoose");

const schema = new mongoose.Schema(
  {
    email: {
      type: String,
      unique: true,
      trim: true,
      lowercase: true
    },
    password: String,
    full_name: String,
    role: String, // student | teacher | admin
    is_active: {
      type: Boolean,
      default: true
    },
    timezone: String,
    last_login_at: Date
  },
  {
    timestamps: true
  }
);

const User = mongoose.model('User', schema, "users");

module.exports = User;
