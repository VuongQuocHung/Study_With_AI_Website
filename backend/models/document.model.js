const mongoose = require('mongoose');

const documentSchema = new mongoose.Schema({
  title: { type: String, required: true, trim: true, maxlength: 160 },
  author: { type: String, required: true, trim: true, maxlength: 100 },
  scope: { type: String, enum: ['teacher', 'student'], required: true, index: true },
  courseId: { type: String, required: true, index: true },
  courseName: { type: String, required: true, trim: true },
  originalName: { type: String, required: true },
  mimeType: { type: String, default: 'application/pdf' },
  bytes: { type: Number, required: true },
  fileUrl: { type: String, required: true },
  publicId: { type: String, required: true, unique: true },
  uploadedBy: { type: String, required: true, index: true },
}, { timestamps: true });

documentSchema.index({ scope: 1, courseId: 1, createdAt: -1 });

module.exports = mongoose.model('Document', documentSchema, 'documents');
