const multer = require('multer');

const MAX_PDF_SIZE = 15 * 1024 * 1024;

const upload = multer({
  storage: multer.memoryStorage(),
  limits: { fileSize: MAX_PDF_SIZE, files: 1 },
  fileFilter: (_req, file, callback) => {
    const isPdf = file.mimetype === 'application/pdf' && file.originalname.toLowerCase().endsWith('.pdf');
    callback(isPdf ? null : new multer.MulterError('LIMIT_UNEXPECTED_FILE', 'file'), isPdf);
  },
});

module.exports = { upload, MAX_PDF_SIZE };
