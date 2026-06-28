const mongoose = require("mongoose");

const schema = new mongoose.Schema(
  {
    _id: String,
    course_id: String,
    name: String,
    bkt_default_params: Object // { p_init, p_transit, p_slip, p_guess }
  },
  {
    timestamps: true,
    _id: false
  }
);

schema.index({ course_id: 1 });

const Topic = mongoose.model('Topic', schema, "topics");

module.exports = Topic;
