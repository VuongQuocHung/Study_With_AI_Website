import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { Card, Button } from '../components/ui';
import { useAuth } from '../context/AuthContext';
import {
  User, Moon, Sun, RefreshCw, Save, LogOut,
  CheckCircle2, AlertTriangle, ChevronRight, Settings,
} from 'lucide-react';

// ============================================================
// Helpers
// ============================================================

/** Đọc trạng thái dark mode từ localStorage */
function getDarkMode(): boolean {
  return localStorage.getItem('theme') === 'dark';
}

/** Áp dụng dark mode lên <html> và lưu localStorage */
function applyTheme(dark: boolean) {
  if (dark) {
    document.documentElement.classList.add('dark');
    localStorage.setItem('theme', 'dark');
  } else {
    document.documentElement.classList.remove('dark');
    localStorage.setItem('theme', 'light');
  }
}

// ============================================================
// Toast Component
// ============================================================
interface ToastProps {
  message: string;
  type: 'success' | 'warning';
  onClose: () => void;
}

function Toast({ message, type, onClose }: ToastProps) {
  useEffect(() => {
    const timer = setTimeout(onClose, 3000);
    return () => clearTimeout(timer);
  }, [onClose]);

  return (
    <div
      className={`fixed bottom-6 right-6 z-50 flex items-center gap-2.5 rounded-xl border px-4 py-3 shadow-lg text-sm font-medium animate-in slide-in-from-bottom-2 duration-300 ${type === 'success'
        ? 'border-success/20 bg-success/10 text-success'
        : 'border-warning/20 bg-warning/10 text-warning'
        }`}
    >
      {type === 'success'
        ? <CheckCircle2 className="h-4 w-4 flex-shrink-0" />
        : <AlertTriangle className="h-4 w-4 flex-shrink-0" />}
      {message}
    </div>
  );
}

// ============================================================
// Section Wrapper — Card với tiêu đề
// ============================================================
function Section({ icon, title, children }: {
  icon: React.ReactNode;
  title: string;
  children: React.ReactNode;
}) {
  return (
    <Card padding="lg">
      {/* Tiêu đề section */}
      <div className="flex items-center gap-2.5 mb-5 pb-4 border-b border-border">
        <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-primary/10 text-primary">
          {icon}
        </div>
        <h2 className="text-base font-bold text-text-primary">{title}</h2>
      </div>
      {children}
    </Card>
  );
}

// ============================================================
// Main Settings Page
// ============================================================
export default function SettingsPage() {
  const { user, logout, updateProfile } = useAuth();
  const navigate = useNavigate();

  // --- State: Hồ sơ ---
  const [nameInput, setNameInput] = useState(user?.full_name || '');
  const [isSaving, setIsSaving] = useState(false);
  const [nameSaved, setNameSaved] = useState(false);

  // --- State: Dark mode ---
  const [isDark, setIsDark] = useState(getDarkMode);

  // --- State: Toast thông báo ---
  const [toast, setToast] = useState<{ message: string; type: 'success' | 'warning' } | null>(null);

  // Áp dụng theme khi component mount (trường hợp user reload trang)
  useEffect(() => {
    applyTheme(isDark);
  }, []);

  // ── Cập nhật full name ──
  async function handleSaveName() {
    const trimmed = nameInput.trim();
    if (!trimmed || trimmed === user?.full_name) return;

    setIsSaving(true);
    const result = await updateProfile(trimmed);
    setIsSaving(false);

    if (result.success) {
      setNameSaved(true);
      setToast({ message: 'Đã cập nhật họ tên!', type: 'success' });
      setTimeout(() => setNameSaved(false), 2000);
    } else {
      setToast({ message: result.message || 'Lỗi khi cập nhật họ tên', type: 'warning' });
    }
  }

  // ── Bật/tắt dark mode ──
  function handleToggleDark() {
    const next = !isDark;
    setIsDark(next);
    applyTheme(next);
    setToast({ message: next ? 'Đã bật giao diện tối' : 'Đã bật giao diện sáng', type: 'success' });
  }

  // ── Đăng xuất ──
  async function handleLogout() {
    await logout();
    navigate('/login');
  }

  return (
    <div className="mx-auto max-w-2xl space-y-6 pb-10">
      {/* Toast thông báo */}
      {toast && (
        <Toast
          message={toast.message}
          type={toast.type}
          onClose={() => setToast(null)}
        />
      )}

      {/* ── Tiêu đề trang ── */}
      <div className="flex items-center gap-3">
        <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-primary/10">
          <Settings className="h-5 w-5 text-primary" />
        </div>
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-text-primary">Cài đặt</h1>
          <p className="text-sm text-text-secondary">Quản lý tài khoản và tuỳ chỉnh ứng dụng</p>
        </div>
      </div>

      {/* ═══════════════════════════════════════════════════
          SECTION 1 — Hồ sơ người dùng
         ═══════════════════════════════════════════════════ */}
      <Section icon={<User className="h-4 w-4" />} title="Hồ sơ người dùng">
        {/* Avatar + tên tài khoản */}
        <div className="flex items-center gap-4 mb-5 p-4 rounded-xl bg-background border border-border">
          {/* Avatar chữ cái */}
          <div className="flex h-14 w-14 flex-shrink-0 items-center justify-center rounded-full bg-primary text-white text-xl font-bold">
            {(user?.full_name || 'U')[0].toUpperCase()}
          </div>
          <div className="min-w-0">
            <p className="font-semibold text-text-primary truncate">
              {user?.full_name || 'Người dùng'}
            </p>
            <p className="text-sm text-text-secondary truncate">{user?.email}</p>
            <p className="text-xs text-text-secondary mt-0.5">
              ID: <span className="font-mono text-primary">{user?._id?.slice(-8) || '—'}</span>
            </p>
          </div>
        </div>

        {/* Đổi họ tên */}
        <div className="space-y-2">
          <label className="block text-sm font-medium text-text-primary">
            Họ và tên
          </label>

          <div className="flex gap-2">
            <input
              type="text"
              value={nameInput}
              onChange={(e) => setNameInput(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && handleSaveName()}
              placeholder="Nhập tên của bạn..."
              className="flex-1 rounded-lg border border-border bg-surface px-3 py-2 text-sm text-text-primary placeholder:text-text-secondary focus:outline-none focus:ring-2 focus:ring-primary/30 focus:border-primary transition-all"
            />
            <Button
              variant="primary"
              size="sm"
              onClick={handleSaveName}
              disabled={!nameInput.trim() || nameInput.trim() === user?.full_name || isSaving}
            >
              {isSaving ? (
                'Đang lưu...'
              ) : nameSaved ? (
                <CheckCircle2 className="h-4 w-4" />
              ) : (
                <><Save className="h-4 w-4" /> Lưu</>
              )}
            </Button>
          </div>
        </div>
      </Section>

      {/* ═══════════════════════════════════════════════════
          SECTION 2 — Giao diện
         ═══════════════════════════════════════════════════ */}
      <Section icon={<Moon className="h-4 w-4" />} title="Giao diện">
        <div className="flex items-center justify-between">
          {/* Mô tả */}
          <div className="flex items-center gap-3">
            <div className={`flex h-10 w-10 items-center justify-center rounded-xl transition-colors ${isDark ? 'bg-slate-800 text-yellow-400' : 'bg-amber-50 text-amber-500'
              }`}>
              {isDark ? <Moon className="h-5 w-5" /> : <Sun className="h-5 w-5" />}
            </div>
            <div>
              <p className="text-sm font-semibold text-text-primary">
                {isDark ? 'Giao diện tối (Dark mode)' : 'Giao diện sáng (Light mode)'}
              </p>
              <p className="text-xs text-text-secondary">
                {isDark ? 'Đang dùng nền tối, phù hợp ban đêm' : 'Đang dùng nền sáng, phù hợp ban ngày'}
              </p>
            </div>
          </div>

          {/* Toggle switch */}
          <button
            onClick={handleToggleDark}
            className={`relative inline-flex h-7 w-12 flex-shrink-0 items-center rounded-full transition-colors duration-300 focus:outline-none ${isDark ? 'bg-primary' : 'bg-gray-200'
              }`}
            role="switch"
            aria-checked={isDark}
          >
            <span
              className={`inline-block h-5 w-5 transform rounded-full bg-white shadow-md transition-transform duration-300 ${isDark ? 'translate-x-6' : 'translate-x-1'
                }`}
            />
          </button>
        </div>

        {/* Preview mini */}
        <div className={`mt-4 rounded-xl border p-3 text-xs transition-colors duration-300 ${isDark
          ? 'bg-slate-900 border-slate-700 text-slate-300'
          : 'bg-gray-50 border-gray-200 text-gray-600'
          }`}>
          <p className="font-medium mb-1">Xem trước:</p>
          <div className={`h-2 w-24 rounded-full mb-1 ${isDark ? 'bg-slate-700' : 'bg-gray-300'}`} />
          <div className={`h-2 w-16 rounded-full ${isDark ? 'bg-slate-700' : 'bg-gray-300'}`} />
        </div>
      </Section>

      {/* ═══════════════════════════════════════════════════
          SECTION 3 — Lịch sử bài thi
         ═══════════════════════════════════════════════════ */}
      <Section icon={<RefreshCw className="h-4 w-4" />} title="Lịch sử bài thi">
        {/* Lịch sử bài thi (link) */}
        <button
          onClick={() => navigate('/exam-history')}
          className="w-full flex items-center justify-between rounded-xl border border-border p-3.5 hover:bg-background transition-colors text-left group"
        >
          <div>
            <p className="text-sm font-medium text-text-primary">Xem lịch sử bài thi</p>
            <p className="text-xs text-text-secondary">Tất cả các lần làm bài của bạn</p>
          </div>
          <ChevronRight className="h-4 w-4 text-text-secondary group-hover:text-primary transition-colors" />
        </button>
      </Section>

      {/* ═══════════════════════════════════════════════════
          Nút Đăng xuất
         ═══════════════════════════════════════════════════ */}
      <Button
        variant="outline"
        className="w-full !border-danger/30 !text-danger hover:!bg-danger/5"
        onClick={handleLogout}
      >
        <LogOut className="h-4 w-4" />
        Đăng xuất
      </Button>
    </div>
  );
}
