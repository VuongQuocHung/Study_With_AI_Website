const User = require('../models/user.model');
const bcrypt = require('bcryptjs');
const jwt = require('jsonwebtoken');

const authCookieOptions = {
  httpOnly: true,
  secure: process.env.NODE_ENV === 'production' ? true : false, // true: web là https, false: web là http
  sameSite: process.env.NODE_ENV === 'production' ? 'none' : 'lax'
};

// [POST] /users/register (Đăng ký / Sign up)
module.exports.register = async (req, res) => {
  try {
    const { email, password, full_name, timezone } = req.body;

    if (!email || !password || !full_name) {
      return res.status(400).json({ code: 400, message: "Thiếu thông tin bắt buộc (email, password, full_name)" });
    }

    const existUser = await User.findOne({ email });
    if (existUser) {
      return res.status(400).json({ 
        code: 400, 
        message: "Email đã tồn tại trong hệ thống" 
      });
    }

    const salt = await bcrypt.genSalt(10);
    const hashedPassword = await bcrypt.hash(password, salt);

    const newUser = new User({
      _id: `sv_${Math.random().toString(36).slice(2, 10)}`,
      email,
      password: hashedPassword,
      full_name,
      role: 'student',
      timezone: timezone || 'Asia/Ho_Chi_Minh'
    });

    await newUser.save();

    const userResponse = newUser.toObject();
    delete userResponse.password;

    return res.status(201).json({
      code: 201,
      message: "Đăng ký tài khoản thành công!",
      data: userResponse
    });
  } catch (error) {
    return res.status(500).json({ code: 500, message: "Lỗi máy chủ", error: error.message });
  }
};

// [POST] /users/login (Đăng nhập / Sign in)
module.exports.login = async (req, res) => {
  try {
    const { email, password } = req.body;

    if (!email || !password) {
      return res.status(400).json({ code: 400, message: "Vui lòng cung cấp email và mật khẩu" });
    }

    const user = await User.findOne({ email });
    if (!user) {
      return res.status(400).json({ code: 400, message: "Email hoặc mật khẩu không chính xác" });
    }

    if (!user.is_active) {
      return res.status(400).json({ code: 400, message: "Tài khoản của bạn đã bị khóa" });
    }

    const isMatch = await bcrypt.compare(password, user.password);
    if (!isMatch) {
      return res.status(400).json({ code: 400, message: "Email hoặc mật khẩu không chính xác" });
    }

    // Cập nhật thời gian đăng nhập
    user.last_login_at = new Date();
    await user.save();

    const token = jwt.sign(
      { id: user._id, role: user.role },
      process.env.JWT_SECRET || 'jwt_default_secret_key',
      { expiresIn: '7d' }
    );

    const userResponse = user.toObject();
    delete userResponse.password;

    res.cookie('token', token, {
      ...authCookieOptions,
      maxAge: 7 * 24 * 60 * 60 * 1000 // 7 ngày
    });

    return res.status(200).json({
      code: 200,
      message: "Đăng nhập thành công!",
      token,
      data: userResponse
    });
  } catch (error) {
    return res.status(500).json({ code: 500, message: "Lỗi máy chủ", error: error.message });
  }
};

// [POST] /users/logout (Đăng xuất / Sign out)
module.exports.logout = async (req, res) => {
  try {
    res.clearCookie('token', authCookieOptions);
    return res.status(200).json({
      code: 200,
      message: "Đăng xuất thành công!"
    });
  } catch (error) {
    return res.status(500).json({ code: 500, message: "Lỗi máy chủ", error: error.message });
  }
};

// [GET] /api/v1/users/me - xác thực cookie và trả về người dùng hiện tại
module.exports.getMe = async (req, res) => {
  try {
    const user = await User.findById(req.user.id).lean();
    if (!user || !user.is_active) {
      return res.status(401).json({ code: 401, message: 'Tài khoản không tồn tại hoặc đã bị khóa.' });
    }

    delete user.password;
    return res.status(200).json({ code: 200, data: user });
  } catch (error) {
    return res.status(500).json({ code: 500, message: 'Lỗi máy chủ', error: error.message });
  }
};

// [PATCH] /users/profile (Cập nhật thông tin cá nhân)
module.exports.updateProfile = async (req, res) => {
  try {
    const userId = req.user.id;

    const { full_name } = req.body;

    if (!full_name) {
      return res.status(400).json({ code: 400, message: "Vui lòng cung cấp full_name" });
    }

    const user = await User.findById(userId);
    if (!user) {
      return res.status(404).json({ code: 404, message: "Người dùng không tồn tại" });
    }

    user.full_name = full_name;
    await user.save();

    const userResponse = user.toObject();
    delete userResponse.password;

    return res.status(200).json({
      code: 200,
      message: "Cập nhật thông tin thành công!",
      data: userResponse
    });
  } catch (error) {
    return res.status(500).json({ code: 500, message: "Lỗi máy chủ", error: error.message });
  }
};
