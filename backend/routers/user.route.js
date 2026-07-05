const express = require('express');
const router = express.Router();
const controller = require('../controllers/user.controller');
const { requireAuth } = require('../middleware/auth.middleware');

router.post('/register', controller.register);
router.post('/login', controller.login);
router.post('/logout', controller.logout);
router.get('/me', requireAuth, controller.getMe);
router.patch('/profile', requireAuth, controller.updateProfile);

module.exports = router;
