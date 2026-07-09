const BACKEND_URL = import.meta.env.VITE_BACKEND_URL || 'http://localhost:8000';
const DOCUMENT_CACHE_PREFIX = 'library_documents:';
const COURSES_CACHE_KEY = 'library_courses';
const LIBRARY_CACHE_TTL_MS = 15 * 60 * 1000;

interface TimedCacheEntry<T> {
  cached_at: number;
  data: T;
}

export type LibraryScope = 'teacher' | 'student';

export interface LibraryCourse {
  id: string;
  name: string;
}

export interface LibraryDocument {
  id: string;
  title: string;
  author: string;
  scope: LibraryScope;
  courseId: string;
  courseName: string;
  originalName: string;
  mimeType: string;
  bytes: number;
  fileUrl: string;
  uploadedBy: string;
  createdAt: string;
  canDelete: boolean;
}

const parseResponse = async <T>(response: Response): Promise<T> => {
  if (response.ok) return response.status === 204 ? (undefined as T) : response.json();
  const body = await response.json().catch(() => ({}));
  throw new Error(body.message || 'Không thể kết nối đến máy chủ.');
};

const loadTimedCache = <T>(key: string): T | null => {
  try {
    const raw = localStorage.getItem(key);
    if (!raw) return null;

    const entry = JSON.parse(raw) as TimedCacheEntry<T>;
    if (!entry?.data || typeof entry.cached_at !== 'number') return null;
    if (Date.now() - entry.cached_at >= LIBRARY_CACHE_TTL_MS) return null;

    return entry.data;
  } catch {
    return null;
  }
};

const saveTimedCache = <T>(key: string, data: T) => {
  try {
    localStorage.setItem(key, JSON.stringify({ cached_at: Date.now(), data }));
  } catch {
    // Cache chỉ tối ưu UX, lỗi storage không nên chặn người dùng.
  }
};

const clearDocumentCache = (scope?: LibraryScope) => {
  try {
    const prefix = scope ? `${DOCUMENT_CACHE_PREFIX}${scope}` : DOCUMENT_CACHE_PREFIX;
    Object.keys(localStorage)
      .filter((key) => key.startsWith(prefix))
      .forEach((key) => localStorage.removeItem(key));
  } catch {
    // Không chặn luồng chính nếu localStorage lỗi.
  }
};

export const getDocuments = async (scope: LibraryScope) => {
  const cacheKey = `${DOCUMENT_CACHE_PREFIX}${scope}`;
  const cached = loadTimedCache<LibraryDocument[]>(cacheKey);
  if (cached) return cached;

  const response = await fetch(`${BACKEND_URL}/api/v1/documents/${scope}`, { credentials: 'include' });
  const data = await parseResponse<LibraryDocument[]>(response);
  saveTimedCache(cacheKey, data);
  return data;
};

export const getLibraryCourses = async () => {
  const cached = loadTimedCache<LibraryCourse[]>(COURSES_CACHE_KEY);
  if (cached) return cached;

  const response = await fetch(`${BACKEND_URL}/courses`, { credentials: 'include' });
  const data = await parseResponse<LibraryCourse[]>(response);
  saveTimedCache(COURSES_CACHE_KEY, data);
  return data;
};

export const uploadDocument = async (scope: LibraryScope, data: FormData) => {
  const response = await fetch(`${BACKEND_URL}/api/v1/documents/${scope}`, {
    method: 'POST', credentials: 'include', body: data,
  });
  const created = await parseResponse<LibraryDocument>(response);
  clearDocumentCache(scope);
  return created;
};

export const deleteDocument = async (id: string) => {
  const response = await fetch(`${BACKEND_URL}/api/v1/documents/${id}`, {
    method: 'DELETE', credentials: 'include',
  });
  const result = await parseResponse<void>(response);
  clearDocumentCache();
  return result;
};

export const getDocumentDownloadUrl = (id: string) => `${BACKEND_URL}/api/v1/documents/${id}/download`;

// Endpoint preview của backend giữ tên file UTF-8 đã chuẩn hóa cho trình xem PDF.
export const getDocumentPreviewUrl = (id: string) => `${BACKEND_URL}/api/v1/documents/${id}/preview`;
