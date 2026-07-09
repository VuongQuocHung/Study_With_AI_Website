import { useEffect, useMemo, useRef, useState, type ChangeEvent, type FormEvent } from 'react';
import { ArrowLeft, Download, ExternalLink, Eye, FileText, Loader2, Plus, Search, Trash2, UploadCloud, X } from 'lucide-react';
import { Link } from 'react-router-dom';
import { CollapsibleFolder } from '../ui';
import { useAuth } from '../../context/AuthContext';
import {
  deleteDocument, getDocumentDownloadUrl, getDocumentPreviewUrl, getDocuments, getLibraryCourses, uploadDocument,
  type LibraryCourse, type LibraryDocument, type LibraryScope,
} from '../../api/library';

const MAX_FILE_SIZE = 15 * 1024 * 1024;

interface Props {
  scope: LibraryScope;
  title: string;
  description: string;
  accent: 'primary' | 'blue';
}

const formatBytes = (bytes: number) => {
  if (!bytes) return '0 KB';
  const units = ['B', 'KB', 'MB', 'GB'];
  const index = Math.min(Math.floor(Math.log(bytes) / Math.log(1024)), units.length - 1);
  return `${(bytes / 1024 ** index).toFixed(index > 1 ? 1 : 0)} ${units[index]}`;
};

const formatDate = (value: string) => new Intl.DateTimeFormat('vi-VN', {
  day: '2-digit', month: '2-digit', year: 'numeric',
}).format(new Date(value));

export default function DocumentLibraryPage({ scope, title, description, accent }: Props) {
  const { user } = useAuth();
  const [documents, setDocuments] = useState<LibraryDocument[]>([]);
  const [courses, setCourses] = useState<LibraryCourse[]>([]);
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [showModal, setShowModal] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [previewDocument, setPreviewDocument] = useState<LibraryDocument | null>(null);
  const [expanded, setExpanded] = useState<Record<string, boolean>>({});
  const [file, setFile] = useState<File | null>(null);
  const [titleInput, setTitleInput] = useState('');
  const [author, setAuthor] = useState('');
  const [courseId, setCourseId] = useState('');
  const fileInputRef = useRef<HTMLInputElement>(null);

  const isBlue = accent === 'blue';
  const canUpload = scope !== 'teacher' || user?.role === 'teacher';
  const accentText = isBlue ? 'text-secondary' : 'text-primary';
  const accentBg = isBlue ? 'bg-secondary hover:bg-secondary-dark' : 'bg-primary hover:bg-primary-dark';
  const accentSoft = isBlue ? 'bg-secondary/10 text-secondary' : 'bg-primary/10 text-primary';

  useEffect(() => {
    let active = true;
    Promise.all([getDocuments(scope), getLibraryCourses()])
      .then(([documentData, courseData]) => {
        if (!active) return;
        setDocuments(documentData);
        setCourses(courseData);
      })
      .catch((caught: Error) => active && setError(caught.message))
      .finally(() => active && setLoading(false));
    return () => { active = false; };
  }, [scope]);

  const documentsByCourse = useMemo(() => documents.reduce<Record<string, LibraryDocument[]>>((groups, document) => {
    (groups[document.courseId] ||= []).push(document);
    return groups;
  }, {}), [documents]);

  const visibleCourses = useMemo(() => {
    const query = search.trim().toLocaleLowerCase('vi');
    if (!query) return courses;
    return courses.filter((course) => course.name.toLocaleLowerCase('vi').includes(query)
      || (documentsByCourse[course.id] || []).some((document) => [document.title, document.author]
        .some((value) => value.toLocaleLowerCase('vi').includes(query))));
  }, [courses, documentsByCourse, search]);

  useEffect(() => {
    if (!previewDocument) return undefined;
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setPreviewDocument(null);
    };
    window.addEventListener('keydown', closeOnEscape);
    return () => window.removeEventListener('keydown', closeOnEscape);
  }, [previewDocument]);

  const openUpload = () => {
    setError('');
    setAuthor(user?.full_name || '');
    setShowModal(true);
  };

  const selectFile = (selected?: File) => {
    setError('');
    if (!selected) return setFile(null);
    if (selected.type !== 'application/pdf' || !selected.name.toLowerCase().endsWith('.pdf')) {
      setFile(null);
      return setError('Chỉ chấp nhận file PDF.');
    }
    if (selected.size > MAX_FILE_SIZE) {
      setFile(null);
      return setError('File PDF không được vượt quá 15 MB.');
    }
    setFile(selected);
    if (!titleInput) setTitleInput(selected.name.replace(/\.pdf$/i, ''));
  };

  const resetForm = () => {
    setFile(null);
    setTitleInput('');
    setAuthor('');
    setCourseId('');
    if (fileInputRef.current) fileInputRef.current.value = '';
  };

  const handleUpload = async (event: FormEvent) => {
    event.preventDefault();
    if (!file) return setError('Vui lòng chọn file PDF cần upload.');
    if (!courseId) return setError('Vui lòng chọn môn học của tài liệu.');

    const formData = new FormData();
    formData.append('title', titleInput.trim());
    formData.append('author', author.trim());
    formData.append('courseId', courseId);
    formData.append('file', file);

    setUploading(true);
    setError('');
    try {
      const created = await uploadDocument(scope, formData);
      setDocuments((current) => [created, ...current]);
      setExpanded((current) => ({ ...current, [created.courseId]: true }));
      setShowModal(false);
      resetForm();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : 'Upload PDF thất bại.');
    } finally {
      setUploading(false);
    }
  };

  const handleDelete = async (document: LibraryDocument) => {
    if (!window.confirm(`Xóa tài liệu “${document.title}”? File trên Cloudinary cũng sẽ bị xóa.`)) return;
    setDeletingId(document.id);
    setError('');
    try {
      await deleteDocument(document.id);
      setDocuments((current) => current.filter((item) => item.id !== document.id));
      if (previewDocument?.id === document.id) setPreviewDocument(null);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : 'Không thể xóa tài liệu.');
    } finally {
      setDeletingId(null);
    }
  };

  if (loading) return (
    <div className="flex h-[50vh] flex-col items-center justify-center gap-3 text-text-secondary">
      <Loader2 className={`h-8 w-8 animate-spin ${accentText}`} />
      <p className="text-sm">Đang tải thư viện tài liệu...</p>
    </div>
  );

  return (
    <div className="mx-auto max-w-6xl space-y-6 pb-12">
      <div className="flex flex-col gap-5 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <Link to="/library" className="mb-3 inline-flex items-center gap-1.5 text-sm font-medium text-text-secondary hover:text-primary">
            <ArrowLeft className="h-4 w-4" /> Quay lại thư viện
          </Link>
          <h1 className="text-3xl font-bold tracking-tight text-text-primary">{title}</h1>
          <p className="mt-1 text-sm text-text-secondary">{description}</p>
        </div>
        {canUpload ? (
          <button onClick={openUpload} className={`inline-flex items-center justify-center gap-2 rounded-xl px-4 py-2.5 text-sm font-semibold text-white shadow-sm ${accentBg}`}>
            <Plus className="h-4 w-4" /> Upload PDF
          </button>
        ) : (
          <span className="rounded-xl border border-border bg-surface px-4 py-2.5 text-sm font-medium text-text-secondary">
            Chỉ giáo viên được upload
          </span>
        )}
      </div>

      {error && <div role="alert" className="flex items-start justify-between gap-3 rounded-xl border border-danger/20 bg-danger/10 px-4 py-3 text-sm text-danger">
        <span>{error}</span><button onClick={() => setError('')} aria-label="Đóng thông báo"><X className="h-4 w-4" /></button>
      </div>}

      <div className="relative">
        <Search className="absolute left-3.5 top-1/2 h-5 w-5 -translate-y-1/2 text-text-muted" />
        <input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Tìm môn học hoặc tài liệu..." className="w-full rounded-xl border border-border bg-surface py-3 pl-11 pr-4 text-sm text-text-primary shadow-sm outline-none focus:border-primary focus:ring-2 focus:ring-primary/15" />
      </div>

      <div className="space-y-5">
        {visibleCourses.length === 0 ? (
          <div className="rounded-2xl border border-dashed border-border bg-surface px-6 py-16 text-center text-sm text-text-secondary">
            {courses.length ? 'Không tìm thấy môn học hoặc tài liệu phù hợp.' : 'Chưa có môn học nào trong hệ thống.'}
          </div>
        ) : visibleCourses.map((course) => {
          const courseDocuments = documentsByCourse[course.id] || [];
          return (
            <CollapsibleFolder
              key={course.id}
              title={course.name}
              subtitle={<span className="text-sm text-text-secondary">{courseDocuments.length} tài liệu</span>}
              isExpanded={Boolean(expanded[course.id])}
              onToggle={() => setExpanded((current) => ({ ...current, [course.id]: !current[course.id] }))}
              iconColorClass={accentText}
              hoverBorderClass={isBlue ? 'hover:border-secondary/25' : 'hover:border-primary/25'}
            >
              {courseDocuments.length === 0 ? (
                <div className="mx-1 mb-5 rounded-xl border border-dashed border-border bg-background px-5 py-8 text-center text-sm text-text-secondary">
                  Chưa có tài liệu trong môn học này.
                </div>
              ) : (
                <div className="mb-6 grid gap-4 px-1 sm:grid-cols-2 lg:grid-cols-3">
                  {courseDocuments.map((document) => (
                    <article key={document.id} className="flex min-h-44 flex-col rounded-xl border border-border bg-surface p-5 shadow-sm transition hover:-translate-y-0.5 hover:shadow-md">
                      <button type="button" onClick={() => setPreviewDocument(document)} className="flex items-start gap-3 rounded-lg text-left outline-none transition hover:text-primary focus-visible:ring-2 focus-visible:ring-primary/30">
                        <div className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-lg ${accentSoft}`}><FileText className="h-5 w-5" /></div>
                        <div className="min-w-0"><h3 className="line-clamp-2 font-semibold text-text-primary" title={document.title}>{document.title}</h3><p className="mt-1 truncate text-xs text-text-secondary">Bởi {document.author}</p></div>
                      </button>
                      <div className="mt-auto pt-5">
                        <button type="button" onClick={() => setPreviewDocument(document)} title={document.originalName} className="mb-3 block w-full truncate rounded-md text-left text-xs text-text-muted outline-none hover:text-text-primary focus-visible:ring-2 focus-visible:ring-primary/30">
                          {document.originalName}
                        </button>
                        <div className="flex items-center justify-between border-t border-border pt-3">
                          <span className="text-xs text-text-secondary">{formatDate(document.createdAt)} · {formatBytes(document.bytes)}</span>
                          <div className="flex items-center gap-1">
                            <button type="button" onClick={() => setPreviewDocument(document)} title="Xem trước PDF" className="rounded-lg p-2 text-text-secondary hover:bg-surface-hover hover:text-text-primary"><Eye className="h-4 w-4" /></button>
                            <a href={getDocumentDownloadUrl(document.id)} title="Tải xuống" className={`rounded-lg p-2 hover:bg-surface-hover ${accentText}`}><Download className="h-4 w-4" /></a>
                            {document.canDelete && <button disabled={deletingId === document.id} onClick={() => handleDelete(document)} title="Xóa" className="rounded-lg p-2 text-text-secondary hover:bg-danger/10 hover:text-danger disabled:opacity-50">{deletingId === document.id ? <Loader2 className="h-4 w-4 animate-spin" /> : <Trash2 className="h-4 w-4" />}</button>}
                          </div>
                        </div>
                      </div>
                    </article>
                  ))}
                </div>
              )}
            </CollapsibleFolder>
          );
        })}
      </div>

      {showModal && <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/55 p-4 backdrop-blur-sm" onMouseDown={(event) => { if (event.target === event.currentTarget && !uploading) setShowModal(false); }}>
        <div role="dialog" aria-modal="true" className="max-h-[92vh] w-full max-w-lg overflow-y-auto rounded-2xl bg-surface p-6 shadow-2xl">
          <div className="mb-5 flex items-center justify-between">
            <div><h2 className="text-lg font-bold text-text-primary">Upload {title.toLowerCase()}</h2><p className="text-xs text-text-secondary">Chọn môn học và file PDF tối đa 15 MB.</p></div>
            <button type="button" disabled={uploading} onClick={() => setShowModal(false)} className="rounded-lg p-2 text-text-secondary hover:bg-surface-hover"><X className="h-5 w-5" /></button>
          </div>
          <form onSubmit={handleUpload} className="space-y-4">
            <div onDragOver={(event) => event.preventDefault()} onDrop={(event) => { event.preventDefault(); selectFile(event.dataTransfer.files[0]); }} onClick={() => fileInputRef.current?.click()} className={`cursor-pointer rounded-xl border-2 border-dashed p-5 text-center transition hover:bg-surface-hover ${file ? 'border-success bg-success/5' : 'border-border'}`}>
              <input ref={fileInputRef} type="file" accept="application/pdf,.pdf" className="hidden" onChange={(event: ChangeEvent<HTMLInputElement>) => selectFile(event.target.files?.[0])} />
              <UploadCloud className={`mx-auto h-8 w-8 ${file ? 'text-success' : accentText}`} />
              <p className="mt-2 text-sm font-medium text-text-primary">{file ? file.name : 'Chọn hoặc kéo thả file PDF'}</p>
              <p className="mt-1 text-xs text-text-secondary">{file ? formatBytes(file.size) : 'Chỉ PDF · tối đa 15 MB'}</p>
            </div>
            <label className="block text-sm font-medium text-text-secondary">Môn học
              <select required value={courseId} onChange={(event) => setCourseId(event.target.value)} className="mt-1.5 w-full rounded-lg border border-border bg-background px-3 py-2.5 text-sm text-text-primary outline-none focus:border-primary">
                <option value="">Chọn môn học...</option>
                {courses.map((course) => <option key={course.id} value={course.id}>{course.name}</option>)}
              </select>
            </label>
            <label className="block text-sm font-medium text-text-secondary">Tên tài liệu<input required maxLength={160} value={titleInput} onChange={(event) => setTitleInput(event.target.value)} className="mt-1.5 w-full rounded-lg border border-border bg-background px-3 py-2.5 text-sm text-text-primary outline-none focus:border-primary" /></label>
            <label className="block text-sm font-medium text-text-secondary">Tác giả<input required maxLength={100} value={author} onChange={(event) => setAuthor(event.target.value)} className="mt-1.5 w-full rounded-lg border border-border bg-background px-3 py-2.5 text-sm text-text-primary outline-none focus:border-primary" /></label>
            <div className="flex justify-end gap-3 pt-2">
              <button type="button" disabled={uploading} onClick={() => setShowModal(false)} className="rounded-lg px-4 py-2 text-sm font-medium text-text-secondary hover:bg-surface-hover">Hủy</button>
              <button type="submit" disabled={uploading || !file || !courseId} className={`inline-flex items-center gap-2 rounded-lg px-4 py-2 text-sm font-semibold text-white disabled:cursor-not-allowed disabled:opacity-50 ${accentBg}`}>{uploading ? <Loader2 className="h-4 w-4 animate-spin" /> : <UploadCloud className="h-4 w-4" />}{uploading ? 'Đang upload...' : 'Upload PDF'}</button>
            </div>
          </form>
        </div>
      </div>}

      {previewDocument && <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/65 p-3 backdrop-blur-sm sm:p-6" onMouseDown={(event) => { if (event.target === event.currentTarget) setPreviewDocument(null); }}>
        <div role="dialog" aria-modal="true" className="flex h-[92vh] w-full max-w-6xl flex-col overflow-hidden rounded-2xl bg-surface shadow-2xl">
          <div className="flex items-center justify-between gap-3 border-b border-border px-4 py-3 sm:px-5">
            <div className="min-w-0">
              <h2 className="truncate text-base font-semibold text-text-primary" title={previewDocument.title}>{previewDocument.title}</h2>
              <p className="truncate text-xs text-text-secondary" title={previewDocument.originalName}>{previewDocument.originalName}</p>
            </div>
            <div className="flex shrink-0 items-center gap-1">
              {/* Dùng URL preview của backend để trình xem PDF nhận header tên file đã chuẩn hóa. */}
              <a href={getDocumentPreviewUrl(previewDocument.id)} target="_blank" rel="noreferrer" title="Mở trong tab mới" className="rounded-lg p-2 text-text-secondary hover:bg-surface-hover hover:text-text-primary"><ExternalLink className="h-5 w-5" /></a>
              <a href={getDocumentDownloadUrl(previewDocument.id)} title="Tải xuống" className={`rounded-lg p-2 hover:bg-surface-hover ${accentText}`}><Download className="h-5 w-5" /></a>
              <button type="button" onClick={() => setPreviewDocument(null)} title="Đóng" className="rounded-lg p-2 text-text-secondary hover:bg-surface-hover hover:text-text-primary"><X className="h-5 w-5" /></button>
            </div>
          </div>
          <iframe src={getDocumentPreviewUrl(previewDocument.id)} title={`Preview ${previewDocument.title}`} className="min-h-0 flex-1 bg-background" />
        </div>
      </div>}
    </div>
  );
}
