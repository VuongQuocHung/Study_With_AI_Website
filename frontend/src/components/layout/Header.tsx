import React, { useState, useRef, useEffect } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { Bell, ChevronRight, Search, Menu, LogOut } from 'lucide-react';
import { useSidebar } from './Sidebar';
import { useAuth } from '../../context/AuthContext';

const routeLabels: Record<string, string> = {
  '/': 'Trang chủ',
  '/competency-map': 'Bài kiểm tra đầu vào',
  '/study-plan': 'Lộ trình ôn tập',
  '/dashboard': 'Dashboard học tập',
  '/exam-history': 'Lịch sử bài thi',
  '/settings': 'Cài đặt',
};

const Header: React.FC = () => {
  const location = useLocation();
  const navigate = useNavigate();
  const { user, logout } = useAuth();
  const { toggleMobile } = useSidebar();

  const [showDropdown, setShowDropdown] = useState(false);
  const dropdownRef = useRef<HTMLDivElement>(null);

  let currentLabel = routeLabels[location.pathname] || 'Trang chủ';
  // Nếu đang xem kết quả của một lượt thi lịch sử, đổi nhãn breadcrumb thành "Lịch sử bài thi"
  const isHistoryView = location.pathname.startsWith('/result/') && new URLSearchParams(location.search).get('attemptId');
  if (isHistoryView) {
    currentLabel = 'Lịch sử bài thi';
  }

  // Close dropdown on click outside
  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (dropdownRef.current && !dropdownRef.current.contains(event.target as Node)) {
        setShowDropdown(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const handleLogout = async () => {
    await logout();
    navigate('/login', { replace: true });
  };

  const getInitials = (name: string) => {
    return name
      .split(' ')
      .filter(Boolean)
      .map((n) => n[0])
      .join('')
      .slice(0, 2)
      .toUpperCase();
  };

  return (
    <header className="sticky top-0 z-30 flex h-14 items-center justify-between border-b border-white/20 glass px-4 shadow-soft sm:h-16 sm:px-6 transition-all duration-300">
      {/* Left: hamburger + breadcrumb */}
      <div className="flex items-center gap-2 text-sm">
        {/* Hamburger — mobile only */}
        <button
          onClick={toggleMobile}
          className="flex h-9 w-9 items-center justify-center rounded-lg text-text-secondary transition-all hover:bg-black/5 hover:text-text-primary sm:hidden active-press"
          aria-label="Mở menu"
        >
          <Menu className="h-5 w-5" />
        </button>

        <span className="hidden text-text-secondary sm:inline">Hệ thống</span>
        <ChevronRight className="hidden h-3.5 w-3.5 text-text-secondary/50 sm:block" />
        {isHistoryView ? (
          <span 
            className="font-medium text-text-primary cursor-pointer hover:text-primary transition-colors hover:underline"
            onClick={() => navigate('/exam-history')}
          >
            {currentLabel}
          </span>
        ) : (
          <span className="font-medium text-text-primary">{currentLabel}</span>
        )}
      </div>

      {/* Right: actions */}
      <div className="flex items-center gap-2 sm:gap-3">
        <button
          className="flex h-9 w-9 items-center justify-center rounded-lg text-text-secondary transition-all hover:bg-black/5 hover:text-primary active-press"
          aria-label="Tìm kiếm"
        >
          <Search className="h-4.5 w-4.5" />
        </button>

        <button
          className="relative flex h-9 w-9 items-center justify-center rounded-lg text-text-secondary transition-all hover:bg-black/5 hover:text-primary active-press"
          aria-label="Thông báo"
        >
          <Bell className="h-4.5 w-4.5" />
          <span className="absolute right-1.5 top-1.5 h-2 w-2 rounded-full bg-primary ring-2 ring-white animate-pulse" />
        </button>

        <div className="h-6 w-px bg-border hidden sm:block" />

        {/* User Account Menu with Dropdown */}
        <div className="relative" ref={dropdownRef}>
          <button 
            onClick={() => setShowDropdown(!showDropdown)}
            className="flex items-center gap-2 rounded-lg px-1.5 py-1.5 transition-all hover:bg-black/5 sm:px-2 cursor-pointer active-press group" 
            aria-label="Tài khoản"
          >
            <div className="flex h-8 w-8 items-center justify-center rounded-full bg-gradient-to-br from-primary to-primary-dark text-xs font-bold text-white shadow-soft transition-transform group-hover:scale-105">
              {user ? getInitials(user.full_name) : 'US'}
            </div>
            <span className="hidden text-sm font-medium text-text-primary sm:inline">
              {user ? user.full_name : 'Người dùng'}
            </span>
          </button>

          {showDropdown && (
            <div className="absolute right-0 mt-2 w-52 rounded-2xl border border-white/20 glass-panel py-1 shadow-hover z-50 animate-fade-in-up">
              <div className="px-4 py-2 border-b border-border">
                <p className="text-sm font-semibold text-text-primary truncate">{user?.full_name}</p>
                <p className="text-xs text-text-secondary truncate">{user?.email}</p>
                <p className="text-[10px] font-mono text-primary/85 mt-0.5 truncate">{user?._id}</p>
              </div>
              <button
                onClick={handleLogout}
                className="w-full flex items-center gap-2 px-4 py-2.5 text-sm text-danger hover:bg-danger/5 transition-colors text-left cursor-pointer font-medium"
              >
                <LogOut className="h-4 w-4" />
                Đăng xuất
              </button>
            </div>
          )}
        </div>
      </div>
    </header>
  );
};

export default Header;
