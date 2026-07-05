import React, { createContext, useContext, useState, useCallback, useEffect } from 'react';
import { useLocation, Link, useNavigate } from 'react-router-dom';
import {
  Home, Map, ClipboardList, LayoutDashboard,
  FileText, Settings, GraduationCap, ChevronRight, ChevronDown, X, LogOut, Book
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';

// ============================================================
// Sidebar Context — shared between Layout, Header, Sidebar
// ============================================================
interface SidebarContextValue {
  mobileOpen: boolean;
  setMobileOpen: (v: boolean) => void;
  toggleMobile: () => void;
}

const SidebarContext = createContext<SidebarContextValue>({
  mobileOpen: false,
  setMobileOpen: () => {},
  toggleMobile: () => {},
});

export const useSidebar = () => useContext(SidebarContext);

export const SidebarProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [mobileOpen, setMobileOpen] = useState(false);
  const toggleMobile = useCallback(() => setMobileOpen((v) => !v), []);

  // Close on route change
  const location = useLocation();
  useEffect(() => { setMobileOpen(false); }, [location.pathname]);

  // Close on Escape
  useEffect(() => {
    const handler = (e: KeyboardEvent) => { if (e.key === 'Escape') setMobileOpen(false); };
    window.addEventListener('keydown', handler);
    return () => window.removeEventListener('keydown', handler);
  }, []);

  return (
    <SidebarContext.Provider value={{ mobileOpen, setMobileOpen, toggleMobile }}>
      {children}
    </SidebarContext.Provider>
  );
};

// ============================================================
// Nav Items
// ============================================================
interface NavItem {
  label: string;
  path?: string;
  icon: React.ReactNode;
  children?: { label: string; path: string }[];
}

const navItems: NavItem[] = [
  { label: 'Trang chủ', path: '/', icon: <Home className="h-5 w-5" /> },
  { label: 'Bản đồ năng lực', path: '/competency-map', icon: <Map className="h-5 w-5" /> },
  { label: 'Lộ trình ôn tập', path: '/study-plan', icon: <ClipboardList className="h-5 w-5" /> },
  { label: 'Dashboard học tập', path: '/dashboard', icon: <LayoutDashboard className="h-5 w-5" /> },
  { label: 'Lịch sử bài thi', path: '/exam-history', icon: <FileText className="h-5 w-5" /> },
  { 
    label: 'Thư viện', 
    icon: <Book className="h-5 w-5" />, 
    children: [
      { label: 'Tài liệu hệ thống', path: '/library/system' },
      { label: 'Tài liệu nhân viên', path: '/library/employee' }
    ]
  },
  { label: 'Cài đặt', path: '/settings', icon: <Settings className="h-5 w-5" /> },
];

// ============================================================
// Sidebar Content (shared between mobile drawer & desktop)
// ============================================================
function SidebarContent({ collapsed = false, showClose = false }: { collapsed?: boolean; showClose?: boolean }) {
  const location = useLocation();
  const navigate = useNavigate();
  const { setMobileOpen } = useSidebar();
  const { user, logout } = useAuth();

  const [openMenus, setOpenMenus] = useState<Record<string, boolean>>({});
  
  const toggleMenu = (label: string) => {
    setOpenMenus(prev => ({ ...prev, [label]: !prev[label] }));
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

  const handleLogout = async () => {
    await logout();
    navigate('/login', { replace: true });
  };

  return (
    <>
      {/* Logo */}
      <div className={`flex items-center border-b border-border ${collapsed ? 'justify-center px-2 py-4' : 'gap-3 px-5 py-5'}`}>
        <div className="flex h-10 w-10 flex-shrink-0 items-center justify-center rounded-xl bg-primary shadow-sm">
          <GraduationCap className="h-5 w-5 text-white" />
        </div>
        {!collapsed && (
          <div className="min-w-0 flex-1">
            <h1 className="text-sm font-bold tracking-tight text-text-primary">Hệ thống</h1>
            <p className="text-xs font-medium text-primary">Học tập VPStudy</p>
          </div>
        )}
        {showClose && (
          <button
            onClick={() => setMobileOpen(false)}
            className="flex h-8 w-8 items-center justify-center rounded-lg text-text-secondary hover:bg-gray-100"
            aria-label="Đóng menu"
          >
            <X className="h-5 w-5" />
          </button>
        )}
      </div>

      {/* Navigation */}
      <nav className="flex-1 overflow-y-auto px-2 py-4 sm:px-3">
        <div className="space-y-1">
          {navItems.map((item) => {
            if (item.children) {
              const isOpen = openMenus[item.label];
              const isChildActive = item.children.some(child => location.pathname === child.path);
              
              return (
                <div key={item.label} className="space-y-1">
                  <button
                    onClick={() => toggleMenu(item.label)}
                    title={collapsed ? item.label : undefined}
                    className={`w-full group flex items-center justify-between rounded-lg text-sm font-medium transition-all duration-150 active:scale-[0.97] ${
                      collapsed ? 'justify-center px-2 py-2.5' : 'px-3 py-2.5'
                    } ${
                      isChildActive && !isOpen
                        ? 'bg-primary/10 text-primary'
                        : 'text-text-secondary hover:bg-gray-50 hover:text-text-primary'
                    }`}
                    aria-label={item.label}
                  >
                    <div className="flex items-center gap-3">
                      <span className={`flex-shrink-0 transition-colors ${isChildActive ? 'text-primary' : 'text-text-secondary group-hover:text-text-primary'}`}>
                        {item.icon}
                      </span>
                      {!collapsed && <span className="truncate">{item.label}</span>}
                    </div>
                    {!collapsed && (
                      <span className={`flex-shrink-0 transition-transform duration-200 ${isOpen ? 'rotate-180' : ''}`}>
                        <ChevronDown className="h-4 w-4 text-text-secondary" />
                      </span>
                    )}
                  </button>
                  
                  {/* Children */}
                  {!collapsed && isOpen && (
                    <div className="mt-1 space-y-1 pl-10 pr-2">
                      {item.children.map(child => {
                        const isAc = location.pathname === child.path;
                        return (
                          <Link
                            key={child.path}
                            to={child.path}
                            className={`block rounded-md px-3 py-2 text-sm font-medium transition-colors ${
                              isAc ? 'bg-primary/10 text-primary' : 'text-text-secondary hover:bg-gray-50 hover:text-text-primary'
                            }`}
                          >
                            {child.label}
                          </Link>
                        );
                      })}
                    </div>
                  )}
                </div>
              );
            }

            const isActive = location.pathname === item.path;
            return (
              <Link
                key={item.path}
                to={item.path!}
                title={collapsed ? item.label : undefined}
                className={`group flex items-center rounded-lg text-sm font-medium transition-all duration-150 active:scale-[0.97] ${
                  collapsed ? 'justify-center px-2 py-2.5' : 'gap-3 px-3 py-2.5'
                } ${
                  isActive
                    ? 'bg-primary/10 text-primary'
                    : 'text-text-secondary hover:bg-gray-50 hover:text-text-primary'
                }`}
                aria-label={item.label}
              >
                <span className={`flex-shrink-0 transition-colors ${isActive ? 'text-primary' : 'text-text-secondary group-hover:text-text-primary'}`}>
                  {item.icon}
                </span>
                {!collapsed && <span className="flex-1 truncate">{item.label}</span>}
                {!collapsed && isActive && <ChevronRight className="h-4 w-4 text-primary/50" />}
              </Link>
            );
          })}
        </div>
      </nav>

      {/* User Info */}
      <div className={`border-t border-border ${collapsed ? 'px-2 py-3' : 'px-4 py-4 bg-gray-50/20'}`}>
        <div className={`flex items-center justify-between ${collapsed ? 'flex-col gap-2' : 'gap-3'}`}>
          <div className="flex items-center gap-3 min-w-0 flex-1">
            <div className="flex h-9 w-9 flex-shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-primary to-primary-dark text-sm font-bold text-white shadow-sm">
              {user ? getInitials(user.full_name) : 'US'}
            </div>
            {!collapsed && (
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm font-semibold text-text-primary">{user ? user.full_name : 'Người dùng'}</p>
                <p className="truncate text-[10px] font-mono text-text-secondary">{user ? user._id : 'sv_guest'}</p>
              </div>
            )}
          </div>
          
          <button
            onClick={handleLogout}
            className="flex h-8 w-8 flex-shrink-0 items-center justify-center rounded-lg text-text-secondary hover:bg-danger/10 hover:text-danger transition-colors cursor-pointer"
            title="Đăng xuất"
          >
            <LogOut className="h-4.5 w-4.5" />
          </button>
        </div>
      </div>
    </>
  );
}

// ============================================================
// Sidebar Component
// ============================================================
const Sidebar: React.FC = () => {
  const { mobileOpen, setMobileOpen } = useSidebar();

  return (
    <>
      {/* ── Desktop: full sidebar (lg+) ── */}
      <aside className="fixed left-0 top-0 z-40 hidden h-screen w-60 flex-col border-r border-border bg-surface lg:flex" aria-label="Sidebar">
        <SidebarContent />
      </aside>

      {/* ── Tablet: collapsed icon-only sidebar (sm–lg) ── */}
      <aside className="fixed left-0 top-0 z-40 hidden h-screen w-16 flex-col border-r border-border bg-surface sm:flex lg:hidden" aria-label="Sidebar">
        <SidebarContent collapsed />
      </aside>

      {/* ── Mobile: drawer overlay (< sm) ── */}
      {/* Backdrop */}
      <div
        className={`fixed inset-0 z-50 bg-black/50 backdrop-blur-sm transition-opacity duration-200 sm:hidden ${
          mobileOpen ? 'opacity-100' : 'pointer-events-none opacity-0'
        }`}
        onClick={() => setMobileOpen(false)}
        aria-hidden="true"
      />
      {/* Drawer */}
      <aside
        className={`fixed left-0 top-0 z-50 flex h-screen w-72 flex-col bg-surface shadow-2xl transition-transform duration-200 ease-out sm:hidden ${
          mobileOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
        aria-label="Mobile menu"
      >
        <SidebarContent showClose />
      </aside>
    </>
  );
};

export default Sidebar;
