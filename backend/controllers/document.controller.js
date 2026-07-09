const { Readable } = require('stream');
const Document = require('../models/document.model');
const Course = require('../models/course.model');
const { cloudinary, hasCloudinaryConfig } = require('../configs/cloudinary.config');
const { normalizeUploadFilename } = require('../middleware/upload.middleware');

const VALID_SCOPES = new Set(['teacher', 'student']);

const uploadBuffer = (file, scope) => new Promise((resolve, reject) => {
  const stream = cloudinary.uploader
    .upload_stream({
    resource_type: 'raw',
    folder: `vpstudy/library/${scope}`,
    use_filename: true,
    unique_filename: true,
    filename_override: file.originalname,
    }, 
    (error, result) => (error ? reject(error) : resolve(result))
  );

  Readable.from(file.buffer).pipe(stream); 
});

// Gửi tên file UTF-8 cho trình duyệt hiện đại, kèm tên ASCII dự phòng.
const getSafeFilename = (filename) => normalizeUploadFilename(filename || 'document.pdf').replace(/[\r\n"]/g, '_');

const makeContentDisposition = (type, filename) => {
  const safeName = getSafeFilename(filename);
  const asciiName = safeName.normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[^\x20-\x7E]/g, '_');
  return `${type}; filename="${asciiName}"; filename*=UTF-8''${encodeURIComponent(safeName)}`;
};

const serialize = (document, user) => ({
  id: document._id.toString(),
  title: document.title,
  author: document.author,
  scope: document.scope,
  courseId: document.courseId,
  courseName: document.courseName,
  // Chuẩn hóa cả lúc trả dữ liệu để file đã upload trước khi sửa vẫn hiển thị đúng.
  originalName: normalizeUploadFilename(document.originalName),
  mimeType: document.mimeType,
  bytes: document.bytes,
  fileUrl: document.fileUrl,
  uploadedBy: document.uploadedBy,
  createdAt: document.createdAt,
  canDelete: Boolean(user && (user.role === 'admin' || user.id === document.uploadedBy)),
});

module.exports.listDocuments = async (req, res) => {
  try {
    const { scope } = req.params;
    if (!VALID_SCOPES.has(scope)) {
      return res.status(400).json({message: 'Loại thư viện không hợp lệ.' });
    }

    const documents = await Document.find({ scope }).sort({ createdAt: -1 }).lean();
    return res.json(documents.map((document) => serialize(document, req.user)));
  } catch (error) {
    console.error('Không thể tải thư viện:', error);
    return res.status(500).json({ message: 'Không thể tải danh sách tài liệu.' });
  }
};

module.exports.createDocument = async (req, res) => {
  let uploadedAsset;

  try {
    const { scope } = req.params;
    const title = req.body.title?.trim();
    const author = req.body.author?.trim();
    const courseId = req.body.courseId?.trim();

    if (!VALID_SCOPES.has(scope)) {
      return res.status(400).json({ message: 'Loại thư viện không hợp lệ.' });
    }
    if (!req.file) {
      return res.status(400).json({ message: 'Vui lòng chọn một file PDF.' });
    }
    if (!title || !author || !courseId) {
      return res.status(400).json({ message: 'Tên tài liệu, tác giả và môn học là bắt buộc.' });
    }
    if (!hasCloudinaryConfig()) {
      return res.status(503).json({ message: 'Máy chủ chưa được cấu hình Cloudinary.' });
    }

    const course = await Course.findById(courseId).lean();
    if (!course) {
      return res.status(400).json({ message: 'Môn học được chọn không tồn tại.' });
    }

    // Dùng cùng tên file đã sửa cho cả Cloudinary và MongoDB.
    const originalName = normalizeUploadFilename(req.file.originalname);
    req.file.originalname = originalName;

    uploadedAsset = await uploadBuffer(req.file, scope);
    const document = await Document.create({
      title,
      author,
      scope,
      courseId: course._id,
      courseName: course.name,
      originalName,
      mimeType: req.file.mimetype,
      bytes: req.file.size,
      fileUrl: uploadedAsset.secure_url,
      publicId: uploadedAsset.public_id,
      uploadedBy: req.user.id,
    });

    return res.status(201).json(serialize(document.toObject(), req.user));
  } catch (error) {
    if (uploadedAsset?.public_id) {
      await cloudinary.uploader.destroy(uploadedAsset.public_id, { resource_type: 'raw' }).catch(() => undefined);
    }
    console.error('Không thể upload tài liệu:', error);
    return res.status(500).json({ message: 'Upload PDF thất bại. Vui lòng thử lại.' });
  }
};

module.exports.deleteDocument = async (req, res) => {
  try {
    const document = await Document.findById(req.params.id);
    if (!document) {
      return res.status(404).json({ message: 'Không tìm thấy tài liệu.' });
    }
    if (req.user.role !== 'admin' && req.user.id !== document.uploadedBy) {
      return res.status(403).json({ message: 'Bạn không có quyền xóa tài liệu này.' });
    }
    if (!hasCloudinaryConfig()) {
      return res.status(503).json({ message: 'Máy chủ chưa được cấu hình Cloudinary.' });
    }

    const result = await cloudinary.uploader.destroy(document.publicId, { resource_type: 'raw' });
    if (!['ok', 'not found'].includes(result.result)) {
      return res.status(502).json({ message: 'Không thể xóa file trên Cloudinary.' });
    }

    await document.deleteOne();
    return res.status(204).send();
  } catch (error) {
    console.error('Không thể xóa tài liệu:', error);
    return res.status(500).json({ message: 'Không thể xóa tài liệu.' });
  }
};

// Luồng stream dùng chung; disposition quyết định xem inline hay tải xuống.
const streamDocument = async (req, res, disposition) => {
  try {
    const document = await Document.findById(req.params.id).lean();
    if (!document) {
      return res.status(404).json({ message: 'Không tìm thấy tài liệu.' });
    }

    const cloudinaryResponse = await fetch(document.fileUrl);
    if (!cloudinaryResponse.ok || !cloudinaryResponse.body) {
      return res.status(502).json({ message: 'Không thể tải file từ Cloudinary.' });
    }

    res.setHeader('Content-Type', 'application/pdf');
    res.setHeader('Content-Length', document.bytes);
    res.setHeader('Content-Disposition', makeContentDisposition(disposition, document.originalName));
    return Readable.fromWeb(cloudinaryResponse.body).pipe(res);
  } catch (error) {
    console.error('Không thể tải tài liệu:', error);
    if (!res.headersSent) return res.status(500).json({ message: 'Không thể tải tài liệu.' });
    return res.end();
  }
};

module.exports.downloadDocument = (req, res) => streamDocument(req, res, 'attachment');

module.exports.previewDocument = (req, res) => streamDocument(req, res, 'inline');
