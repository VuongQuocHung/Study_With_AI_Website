import React, { useState } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { GraduationCap, Mail, Lock, Eye, EyeOff, AlertCircle } from 'lucide-react';
import { Button, Card } from '../components/ui';

const LoginPage: React.FC = () => {
  const navigate = useNavigate();
  const { login } = useAuth();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!email || !password) {
      setError('Vui lòng nhập đầy đủ email và mật khẩu');
      return;
    }

    setError(null);
    setLoading(true);

    try {
      const result = await login(email, password);
      if (result.success) {
        navigate('/', { replace: true });
      } else {
        setError(result.message || 'Email hoặc mật khẩu không chính xác');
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
            Hệ thống học tập thông minh
          </h2>
          <p className="mt-2 text-center text-sm text-text-secondary">
            Đăng nhập tài khoản của bạn để tiếp tục
          </p>
        </div>

        {/* Card containing login form */}
        <Card padding="lg" className="backdrop-blur-md bg-surface/90 shadow-xl border-border/60">
          <form className="space-y-6" onSubmit={handleSubmit}>
            {/* Error Message */}
            {error && (
              <div className="flex items-center gap-2 rounded-lg bg-danger/10 p-3 text-xs text-danger border border-danger/20 animate-shake">
                <AlertCircle className="h-4.5 w-4.5 flex-shrink-0" />
                <span className="font-medium">{error}</span>
              </div>
            )}

            {/* Email Input */}
            <div className="space-y-1.5">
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
                  autoComplete="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="name@ptit.edu.vn"
                  className="block w-full rounded-lg border border-border bg-gray-50/50 py-2.5 pl-10 pr-3 text-sm text-text-primary placeholder-text-secondary outline-none transition-all focus:border-primary focus:bg-surface focus:ring-1 focus:ring-primary/20"
                />
              </div>
            </div>

            {/* Password Input */}
            <div className="space-y-1.5">
              <div className="flex items-center justify-between">
                <label htmlFor="password" className="text-xs font-bold text-text-secondary uppercase tracking-wider block">
                  Mật khẩu
                </label>
              </div>
              <div className="relative rounded-lg shadow-sm">
                <div className="pointer-events-none absolute inset-y-0 left-0 flex items-center pl-3">
                  <Lock className="h-4 w-4 text-text-secondary/70" />
                </div>
                <input
                  id="password"
                  name="password"
                  type={showPassword ? 'text' : 'password'}
                  autoComplete="current-password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                  className="block w-full rounded-lg border border-border bg-gray-50/50 py-2.5 pl-10 pr-10 text-sm text-text-primary placeholder-text-secondary outline-none transition-all focus:border-primary focus:bg-surface focus:ring-1 focus:ring-primary/20"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword(!showPassword)}
                  className="absolute inset-y-0 right-0 flex items-center pr-3 text-text-secondary/70 hover:text-text-primary transition-colors cursor-pointer"
                  aria-label={showPassword ? 'Ẩn mật khẩu' : 'Hiện mật khẩu'}
                >
                  {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
            </div>

            {/* Submit Button */}
            <div>
              <Button
                type="submit"
                variant="primary"
                fullWidth
                disabled={loading}
                className="py-2.5 font-bold shadow-md shadow-primary/10"
              >
                {loading ? 'Đang xác thực...' : 'Đăng nhập'}
              </Button>
            </div>
          </form>
        </Card>

        {/* Footnote Link */}
        <p className="text-center text-sm text-text-secondary">
          Chưa có tài khoản học tập?{' '}
          <Link to="/register" className="font-semibold text-primary hover:text-primary-dark hover:underline transition-colors">
            Đăng ký ngay
          </Link>
        </p>
      </div>
    </div>
  );
};

export default LoginPage;
