const express = require('express');
const multer = require('multer');
const controller = require('../controllers/document.controller');
const { requireAuth } = require('../middleware/auth.middleware');
const { requireRole } = require('../middleware/role.middleware');
const { upload, MAX_PDF_SIZE } = require('../middleware/upload.middleware');

const router = express.Router();

router.use(requireAuth);

router.get('/:id/download', controller.downloadDocument);
// Preview stream PDF dạng inline với header tên file UTF-8 đã chuẩn hóa.
router.get('/:id/preview', controller.previewDocument);

router.get('/:scope', controller.listDocuments);

router.post('/teacher', 
  requireRole('teacher'), 
  (req, res, next) => { 
    req.params.scope = 'teacher'; 
    next(); 
  }, 
  upload.single('file'), 
  controller.createDocument);

router.post('/student', 
  (req, res, next) => { 
    req.params.scope = 'student'; 
    next(); 
  }, 
  upload.single('file'), 
  controller.createDocument);
router.delete('/:id', controller.deleteDocument);

router.use((error, _req, res, next) => {
  if (!(error instanceof multer.MulterError)) return next(error);

  if (error.code === 'LIMIT_FILE_SIZE') {
    return res.status(413).json({ message: `File PDF không được vượt quá ${MAX_PDF_SIZE / 1024 / 1024} MB.` });
  }
  return res.status(400).json({ message: 'Chỉ chấp nhận một file định dạng PDF.' });
});

module.exports = router;
