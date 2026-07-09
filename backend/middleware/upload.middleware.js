const multer = require('multer');

const MAX_PDF_SIZE = 15 * 1024 * 1024;

// Multer/busboy có thể đọc tên file UTF-8 thành Latin-1; chỉ decode khi có dấu hiệu lỗi font.
const normalizeUploadFilename = (filename = '') => {
  const value = String(filename).normalize('NFC');
  const looksLikeUtf8ReadAsLatin1 = /(?:Ã|Â|Ä|Å|Æ|Ð|ð|áº|á»)/.test(value);
  if (!looksLikeUtf8ReadAsLatin1) return value;

  const decoded = Buffer.from(value, 'latin1').toString('utf8').normalize('NFC');
  return decoded.includes('\uFFFD') ? value : decoded;
};

const upload = multer({
  storage: multer.memoryStorage(),
  limits: { fileSize: MAX_PDF_SIZE, files: 1 },
  fileFilter: (_req, file, callback) => {
    file.originalname = normalizeUploadFilename(file.originalname);
    const isPdf = file.mimetype === 'application/pdf' && file.originalname.toLowerCase().endsWith('.pdf');
    callback(isPdf ? null : new multer.MulterError('LIMIT_UNEXPECTED_FILE', 'file'), isPdf);
  },
});

module.exports = { upload, MAX_PDF_SIZE, normalizeUploadFilename };
