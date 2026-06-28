import React, { useState } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { GraduationCap, User as UserIcon, Mail, Lock, Eye, EyeOff, AlertCircle, CheckCircle } from 'lucide-react';
import { Button, Card } from '../components/ui';

const RegisterPage: React.FC = () => {
  const navigate = useNavigate();
  const { register } = useAuth();

  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');

  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState(false);
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    // Kiểm tra hợp lệ dữ liệu nhập
    if (!fullName || !email || !password || !confirmPassword) {
      setError('Vui lòng nhập đầy đủ các trường thông tin');
      return;
    }

    if (password !== confirmPassword) {
      setError('Mật khẩu và xác nhận mật khẩu không khớp');
      return;
    }

    if (password.length < 6) {
      setError('Mật khẩu phải chứa ít nhất 6 ký tự');
      return;
    }

    setLoading(true);

    try {
      const result = await register(fullName, email, password);
      if (result.success) {
        setSuccess(true);
        setTimeout(() => {
          navigate('/login');
        }, 2000);
      } else {
        setError(result.message || 'Đăng ký không thành công. Email có thể đã tồn tại.');
      }
    } catch (err) {
      console.error(err);
      setError('Đã xảy ra lỗi kết nối máy chủ');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-background px-4 py-12 sm:px-6 lg:px-8 transition-colors duration-200">
      <div className="w-full max-w-md space-y-8">
        {/* Brand Logo & Header */}
        <div className="flex flex-col items-center">
          <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-primary text-white shadow-lg shadow-primary/20">
            <GraduationCap className="h-8 w-8" />
          </div>
          <h2 className="mt-6 text-center text-3xl font-extrabold tracking-tight text-text-primary">
            Tạo tài khoản mới
          </h2>
          <p className="mt-2 text-center text-sm text-text-secondary">
            Bắt đầu ôn tập và cải thiện kiến thức của bạn ngay hôm nay
          </p>
        </div>

        {/* Card containing registration form */}
        <Card padding="lg" className="backdrop-blur-md bg-surface/90 shadow-xl border-border/60">
          {success ? (
            <div className="flex flex-col items-center justify-center py-6 text-center space-y-3">
              <div className="flex h-12 w-12 items-center justify-center rounded-full bg-success/10 text-success">
                <CheckCircle className="h-8 w-8" />
              </div>
              <h3 className="text-lg font-bold text-text-primary">Đăng ký thành công!</h3>
              <p className="text-sm text-text-secondary">
                Đang chuyển hướng bạn đến trang đăng nhập...
              </p>
            </div>
          ) : (
            <form className="space-y-4" onSubmit={handleSubmit}>
              {/* Error Message */}
              {error && (
                <div className="flex items-center gap-2 rounded-lg bg-danger/10 p-3 text-xs text-danger border border-danger/20">
                  <AlertCircle className="h-4.5 w-4.5 flex-shrink-0" />
                  <span className="font-medium">{error}</span>
                </div>
              )}

              {/* Full Name Input */}
              <div className="space-y-1">
                <label htmlFor="fullName" className="text-xs font-bold text-text-secondary uppercase tracking-wider block">
                  Họ và tên
                </label>
                <div className="relative rounded-lg shadow-sm">
                  <div className="pointer-events-none absolute inset-y-0 left-0 flex items-center pl-3">
                    <UserIcon className="h-4 w-4 text-text-secondary/70" />
                  </div>
                  <input
                    id="fullName"
                    name="fullName"
                    type="text"
                    required
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder="Nguyễn Văn A"
                    className="block w-full rounded-lg border border-border bg-gray-50/50 py-2 pl-10 pr-3 text-sm text-text-primary placeholder-text-secondary outline-none transition-all focus:border-primary focus:bg-surface focus:ring-1 focus:ring-primary/20"
                  />
                </div>
              </div>

              {/* Email Input */}
              <div className="space-y-1">
                <label htmlFor="email" className="text-xs font-bold text-text-secondary uppercase tracking-wider block">
                  Địa chỉ Email
                </label>
                <div className="relative rounded-lg shadow-sm">
                  <div className="pointer-events-none absolute inset-y-0 left-0 flex items-center pl-3">
                    <Mail className="h-4 w-4 text-text-secondary/70" />
                  </div>
                  <input
                    id="email"
                    name="email"
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="name@ptit.edu.vn"
                    className="block w-full rounded-lg border border-border bg-gray-50/50 py-2 pl-10 pr-3 text-sm text-text-primary placeholder-text-secondary outline-none transition-all focus:border-primary focus:bg-surface focus:ring-1 focus:ring-primary/20"
                  />
                </div>
              </div>

              {/* Password Input */}
              <div className="space-y-1">
                <label htmlFor="password" className="text-xs font-bold text-text-secondary uppercase tracking-wider block">
                  Mật khẩu
                </label>
                <div className="relative rounded-lg shadow-sm">
                  <div className="pointer-events-none absolute inset-y-0 left-0 flex items-center pl-3">
                    <Lock className="h-4 w-4 text-text-secondary/70" />
                  </div>
                  <input
                    id="password"
                    name="password"
                    type={showPassword ? 'text' : 'password'}
                    required
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="••••••••"
                    className="block w-full rounded-lg border border-border bg-gray-50/50 py-2 pl-10 pr-10 text-sm text-text-primary placeholder-text-secondary outline-none transition-all focus:border-primary focus:bg-surface focus:ring-1 focus:ring-primary/20"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword(!showPassword)}
                    className="absolute inset-y-0 right-0 flex items-center pr-3 text-text-secondary/70 hover:text-text-primary transition-colors cursor-pointer"
                  >
                    {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                  </button>
                </div>
              </div>

              {/* Confirm Password Input */}
              <div className="space-y-1">
                <label htmlFor="confirmPassword" className="text-xs font-bold text-text-secondary uppercase tracking-wider block">
                  Xác nhận mật khẩu
                </label>
                <div className="relative rounded-lg shadow-sm">
                  <div className="pointer-events-none absolute inset-y-0 left-0 flex items-center pl-3">
                    <Lock className="h-4 w-4 text-text-secondary/70" />
                  </div>
                  <input
                    id="confirmPassword"
                    name="confirmPassword"
                    type={showPassword ? 'text' : 'password'}
                    required
                    value={confirmPassword}
                    onChange={(e) => setConfirmPassword(e.target.value)}
                    placeholder="••••••••"
                    className="block w-full rounded-lg border border-border bg-gray-50/50 py-2 pl-10 pr-10 text-sm text-text-primary placeholder-text-secondary outline-none transition-all focus:border-primary focus:bg-surface focus:ring-1 focus:ring-primary/20"
                  />
                </div>
              </div>

              {/* Submit Button */}
              <div className="pt-2">
                <Button
                  type="submit"
                  variant="primary"
                  fullWidth
                  disabled={loading}
                  className="py-2.5 font-bold shadow-md shadow-primary/10"
                >
                  {loading ? 'Đang đăng ký...' : 'Đăng ký tài khoản'}
                </Button>
              </div>
            </form>
          )}
        </Card>

        {/* Footnote Link */}
        <p className="text-center text-sm text-text-secondary">
          Đã có tài khoản?{' '}
          <Link to="/login" className="font-semibold text-primary hover:text-primary-dark hover:underline transition-colors">
            Đăng nhập
          </Link>
        </p>
      </div>
    </div>
  );
};

export default RegisterPage;
