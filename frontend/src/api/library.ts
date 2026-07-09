const BACKEND_URL = import.meta.env.VITE_BACKEND_URL || 'http://localhost:8000';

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

export const getDocuments = async (scope: LibraryScope) => {
  const response = await fetch(`${BACKEND_URL}/api/v1/documents/${scope}`, { credentials: 'include' });
  return parseResponse<LibraryDocument[]>(response);
};

export const getLibraryCourses = async () => {
  const response = await fetch(`${BACKEND_URL}/courses`, { credentials: 'include' });
  return parseResponse<LibraryCourse[]>(response);
};

export const uploadDocument = async (scope: LibraryScope, data: FormData) => {
  const response = await fetch(`${BACKEND_URL}/api/v1/documents/${scope}`, {
    method: 'POST', credentials: 'include', body: data,
  });
  return parseResponse<LibraryDocument>(response);
};

export const deleteDocument = async (id: string) => {
  const response = await fetch(`${BACKEND_URL}/api/v1/documents/${id}`, {
    method: 'DELETE', credentials: 'include',
  });
  return parseResponse<void>(response);
};

export const getDocumentDownloadUrl = (id: string) => `${BACKEND_URL}/api/v1/documents/${id}/download`;

// Endpoint preview của backend giữ tên file UTF-8 đã chuẩn hóa cho trình xem PDF.
export const getDocumentPreviewUrl = (id: string) => `${BACKEND_URL}/api/v1/documents/${id}/preview`;
