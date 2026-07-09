import React, { createContext, useContext, useState, useEffect } from 'react';

export interface User {
  _id: string;
  email: string;
  full_name: string;
  role: string;
  is_active: boolean;
  timezone: string;
}

interface AuthContextType {
  user: User | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<{ success: boolean; message?: string }>;
  register: (fullName: string, email: string, password: string) => Promise<{ success: boolean; message?: string }>;
  logout: () => Promise<void>;
  updateProfile: (fullName: string) => Promise<{ success: boolean; message?: string }>;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

const BACKEND_URL = import.meta.env.VITE_BACKEND_URL || 'http://localhost:8000';

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  // Luôn xác thực phiên với backend; localStorage không phải nguồn xác thực.
  useEffect(() => {
    const checkAuth = async () => {
      try {
        const res = await fetch(`${BACKEND_URL}/api/v1/users/me`, {
          credentials: 'include',
        });
        if (!res.ok) throw new Error('Phiên đăng nhập không hợp lệ');

        const data = await res.json();
        setUser(data.data);
        localStorage.setItem('user', JSON.stringify(data.data));
      } catch (error) {
        console.info('Chưa có phiên đăng nhập hợp lệ:', error);
        setUser(null);
        localStorage.removeItem('user');
      } finally {
        setLoading(false);
      }
    };
    checkAuth();
  }, []);

  const login = async (email: string, password: string) => {
    try {
      const res = await fetch(`${BACKEND_URL}/api/v1/users/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'include', // Để nhận cookie token
        body: JSON.stringify({ email, password }),
      });

      const data = await res.json();
      if (!res.ok) {
        return { success: false, message: data.message || 'Đăng nhập thất bại' };
      }

      // Lưu trữ thông tin user vào state và localStorage
      setUser(data.data);
      localStorage.setItem('user', JSON.stringify(data.data));

      return { success: true };
    } catch (error) {
      console.error('Lỗi đăng nhập:', error);
      return { success: false, message: 'Lỗi kết nối máy chủ' };
    }
  };

  const register = async (fullName: string, email: string, password: string) => {
    try {
      const res = await fetch(`${BACKEND_URL}/api/v1/users/register`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'include',
        body: JSON.stringify({
          full_name: fullName,
          email,
          password,
        }),
      });

      const data = await res.json();
      if (!res.ok) {
        return { success: false, message: data.message || 'Đăng ký thất bại' };
      }

      return { success: true };
    } catch (error) {
      console.error('Lỗi đăng ký:', error);
      return { success: false, message: 'Lỗi kết nối máy chủ' };
    }
  };

  const logout = async () => {
    try {
      await fetch(`${BACKEND_URL}/api/v1/users/logout`, {
        method: 'POST',
        credentials: 'include',
      });
    } catch (error) {
      console.error('Lỗi khi gọi API đăng xuất:', error);
    } finally {
      // Luôn luôn xóa local state dù API có lỗi
      setUser(null);
      localStorage.removeItem('user');
    }
  };

  const updateProfile = async (fullName: string) => {
    try {
      if (!user) return { success: false, message: 'Chưa đăng nhập' };

      const res = await fetch(`${BACKEND_URL}/api/v1/users/profile`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'include',
        body: JSON.stringify({ full_name: fullName }),
      });

      const data = await res.json();
      if (!res.ok) {
        return { success: false, message: data.message || 'Cập nhật thất bại' };
      }

      // Cập nhật state
      const updatedUser = { ...user, full_name: fullName };
      setUser(updatedUser);
      localStorage.setItem('user', JSON.stringify(updatedUser));

      return { success: true };
    } catch (error) {
      console.error('Lỗi cập nhật hồ sơ:', error);
      return { success: false, message: 'Lỗi kết nối máy chủ' };
    }
  };

  return (
    <AuthContext.Provider value={{ user, loading, login, register, logout, updateProfile }}>
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (context === undefined) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
};
