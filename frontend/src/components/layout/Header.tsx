import React from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { Bell, ChevronRight, Search, Menu } from 'lucide-react';
import { useSidebar } from './Sidebar';

const routeLabels: Record<string, string> = {
  '/': 'Trang chủ',
  '/competency-map': 'Bản đồ năng lực',
  '/study-plan': 'Lộ trình ôn tập',
  '/dashboard': 'Dashboard học tập',
  '/exam-history': 'Lịch sử bài thi',
  '/settings': 'Cài đặt',
};

const Header: React.FC = () => {
  const location = useLocation();
  const navigate = useNavigate();
  let currentLabel = routeLabels[location.pathname] || 'Trang chủ';
  // Nếu đang xem kết quả của một lượt thi lịch sử, đổi nhãn breadcrumb thành "Lịch sử bài thi"
  const isHistoryView = location.pathname.startsWith('/result/') && new URLSearchParams(location.search).get('attemptId');
  if (isHistoryView) {
    currentLabel = 'Lịch sử bài thi';
  }
  const { toggleMobile } = useSidebar();

  return (
    <header className="sticky top-0 z-30 flex h-14 items-center justify-between border-b border-border bg-surface px-4 shadow-sm sm:h-16 sm:px-6">
      {/* Left: hamburger + breadcrumb */}
      <div className="flex items-center gap-2 text-sm">
        {/* Hamburger — mobile only */}
        <button
          onClick={toggleMobile}
          className="flex h-9 w-9 items-center justify-center rounded-lg text-text-secondary transition-colors hover:bg-gray-100 hover:text-text-primary sm:hidden"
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
          className="flex h-9 w-9 items-center justify-center rounded-lg text-text-secondary transition-colors hover:bg-gray-100 hover:text-text-primary"
          aria-label="Tìm kiếm"
        >
          <Search className="h-4.5 w-4.5" />
        </button>

        <button
          className="relative flex h-9 w-9 items-center justify-center rounded-lg text-text-secondary transition-colors hover:bg-gray-100 hover:text-text-primary"
          aria-label="Thông báo"
        >
          <Bell className="h-4.5 w-4.5" />
          <span className="absolute right-1.5 top-1.5 h-2 w-2 rounded-full bg-primary ring-2 ring-surface" />
        </button>

        <div className="h-6 w-px bg-border hidden sm:block" />

        <button className="flex items-center gap-2 rounded-lg px-1.5 py-1.5 transition-colors hover:bg-gray-50 sm:px-2" aria-label="Tài khoản">
          <div className="flex h-8 w-8 items-center justify-center rounded-full bg-gradient-to-br from-primary to-primary-dark text-xs font-bold text-white">
            NT
          </div>
          <span className="hidden text-sm font-medium text-text-primary sm:inline">Nguyễn Văn A</span>
        </button>
      </div>
    </header>
  );
};

export default Header;
