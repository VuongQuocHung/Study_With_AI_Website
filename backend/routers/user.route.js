const express = require('express');
const router = express.Router();
const controller = require('../controllers/user.controller');

router.post('/register', controller.register);
router.post('/login', controller.login);
router.post('/logout', controller.logout);
router.patch('/profile', controller.updateProfile);

module.exports = router;
