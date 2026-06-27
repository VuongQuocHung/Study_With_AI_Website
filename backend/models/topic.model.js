const mongoose = require("mongoose");

const schema = new mongoose.Schema(
  {
    course_id: mongoose.Schema.Types.ObjectId,
    name: String,
    bkt_default_params: Object // { p_init, p_transit, p_slip, p_guess }
  },
  {
    timestamps: true
  }
);

schema.index({ course_id: 1 });

const Topic = mongoose.model('Topic', schema, "topics");

module.exports = Topic;
