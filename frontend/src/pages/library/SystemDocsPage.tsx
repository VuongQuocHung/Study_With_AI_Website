import React, { useState, useEffect } from 'react';
import { Plus, FileText, Search, Download, X, Loader2 } from 'lucide-react';
import { CollapsibleFolder } from '../../components/ui';

const BACKEND_URL = import.meta.env.VITE_BACKEND_URL || 'http://localhost:8000';

interface Document {
  id: string;
  title: string;
  author: string;
  date: string;
  size: string;
  category: string;
}

const MOCK_DOCS: Document[] = [
  { id: '1', title: 'Hướng dẫn sử dụng hệ thống VPStudy', author: 'Admin', date: '2023-10-01', size: '2.5 MB', category: 'Quy trình & Hướng dẫn' },
  { id: '2', title: 'Quy trình xử lý sự cố kĩ thuật', author: 'IT Dept', date: '2023-11-15', size: '1.2 MB', category: 'Quy trình & Hướng dẫn' },
  { id: '3', title: 'Tài liệu kiến trúc phần mềm', author: 'Tech Lead', date: '2024-01-20', size: '5.0 MB', category: 'Tài liệu Kỹ thuật' },
  { id: '4', title: 'Tài liệu API Backend', author: 'Backend Team', date: '2024-03-05', size: '1.8 MB', category: 'Tài liệu Kỹ thuật' },
  { id: '5', title: 'Quy định bảo mật hệ thống', author: 'Security Team', date: '2024-02-10', size: '3.1 MB', category: 'Chính sách bảo mật' },
];

export default function SystemDocsPage() {
  const [docs, setDocs] = useState<Document[]>(MOCK_DOCS);
  const [search, setSearch] = useState('');
  const [showAddModal, setShowAddModal] = useState(false);
  const [courses, setCourses] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [expandedCategories, setExpandedCategories] = useState<Record<string, boolean>>({});

  const toggleCategory = (category: string) => {
    setExpandedCategories(prev => ({ ...prev, [category]: !prev[category] }));
  };

  useEffect(() => {
    fetch(`${BACKEND_URL}/courses`, { credentials: 'include' })
      .then(res => res.json())
      .then(data => {
        setCourses(data);
        if (data && data.length > 0) {
          const updatedDocs = MOCK_DOCS.map((doc, idx) => ({
            ...doc,
            category: data[idx % data.length].name
          }));
          setDocs(updatedDocs);
        }
        setLoading(false);
      })
      .catch(err => {
        console.error("Lỗi khi tải môn học", err);
        setLoading(false);
      });
  }, []);

  // Form state
  const [newTitle, setNewTitle] = useState('');
  const [newAuthor, setNewAuthor] = useState('');
  const [newCategory, setNewCategory] = useState('');

  const handleDownload = (doc: Document) => {
    // Tạo file text dummy để tải xuống
    const content = `Nội dung tài liệu: ${doc.title}\nTác giả: ${doc.author}\nNgày cập nhật: ${doc.date}\nPhân loại: ${doc.category}\n\n[ĐÂY LÀ FILE TẢI XUỐNG MÔ PHỎNG TỪ HỆ THỐNG VPSTUDY]`;
    const blob = new Blob([content], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `${doc.title.replace(/\s+/g, '_')}.txt`;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
  };

  const handleAddSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!newTitle || !newAuthor || !newCategory) return;
    
    const newDoc: Document = {
      id: Date.now().toString(),
      title: newTitle,
      author: newAuthor,
      category: newCategory,
      date: new Date().toISOString().split('T')[0],
      size: '1.0 MB',
    };
    
    setDocs([...docs, newDoc]);
    setShowAddModal(false);
    setNewTitle('');
    setNewAuthor('');
    setNewCategory('');
  };

  const filteredDocs = docs.filter(d => 
    d.title.toLowerCase().includes(search.toLowerCase()) || 
    d.author.toLowerCase().includes(search.toLowerCase()) ||
    d.category.toLowerCase().includes(search.toLowerCase())
  );

  // Nhóm tài liệu theo category
  const groupedDocs = filteredDocs.reduce((acc, doc) => {
    if (!acc[doc.category]) acc[doc.category] = [];
    acc[doc.category].push(doc);
    return acc;
  }, {} as Record<string, Document[]>);

  if (loading) {
    return (
      <div className="flex h-[50vh] flex-col items-center justify-center text-center">
        <Loader2 className="h-8 w-8 animate-spin text-primary mb-4" />
        <p className="text-sm text-text-secondary">Đang tải cấu trúc môn học...</p>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-5xl space-y-6 pb-12">
      {/* Header */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-text-primary">Tài liệu hệ thống</h1>
          <p className="text-sm text-text-secondary mt-1">Quản lý và lưu trữ các tài liệu chuẩn của hệ thống.</p>
        </div>
        <button
          onClick={() => setShowAddModal(true)}
          className="inline-flex items-center justify-center gap-2 rounded-lg bg-primary px-4 py-2 text-sm font-medium text-white shadow-sm transition-colors hover:bg-primary-dark"
        >
          <Plus className="h-4 w-4" />
          Thêm tài liệu
        </button>
      </div>

      {/* Search Bar */}
      <div className="relative">
        <Search className="absolute left-3 top-1/2 h-5 w-5 -translate-y-1/2 text-gray-400" />
        <input
          type="text"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Tìm kiếm tài liệu, tác giả hoặc danh mục..."
          className="w-full rounded-lg border border-border bg-surface py-2.5 pl-10 pr-4 text-sm outline-none transition-shadow focus:border-primary focus:ring-2 focus:ring-primary/20"
        />
      </div>

      {/* Document Groups */}
      <div className="space-y-8">
        {Object.entries(groupedDocs).length === 0 ? (
          <div className="py-12 text-center text-text-secondary">Không tìm thấy tài liệu nào phù hợp.</div>
        ) : (
          Object.entries(groupedDocs).map(([category, categoryDocs]) => {
            const isExpanded = !!expandedCategories[category]; // Mặc định đóng

            return (
              <CollapsibleFolder
                key={category}
                title={category}
                subtitle={<span>{categoryDocs.length} tài liệu</span>}
                isExpanded={isExpanded}
                onToggle={() => toggleCategory(category)}
                hoverBorderClass="hover:border-primary/30"
              >
                <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 mb-6 px-1">
                  {categoryDocs.map((doc) => (
                    <div key={doc.id} className="group relative flex flex-col justify-between rounded-xl border border-border bg-surface p-5 shadow-sm transition-all hover:shadow-md hover:border-primary/30">
                      <div className="flex items-start gap-4">
                        <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
                          <FileText className="h-5 w-5" />
                        </div>
                        <div className="flex-1 min-w-0">
                          <h3 className="font-semibold text-text-primary line-clamp-2" title={doc.title}>{doc.title}</h3>
                          <p className="mt-1 text-xs text-text-secondary">Bởi {doc.author}</p>
                        </div>
                      </div>
                      
                      <div className="mt-5 flex items-center justify-between border-t border-border pt-4">
                        <div className="text-xs text-text-secondary">
                          {doc.date} &bull; {doc.size}
                        </div>
                        <button 
                          onClick={() => handleDownload(doc)}
                          title="Tải xuống"
                          className="rounded-md p-1.5 text-text-secondary transition-colors hover:bg-primary/10 hover:text-primary cursor-pointer"
                        >
                          <Download className="h-4 w-4" />
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              </CollapsibleFolder>
            );
          })
        )}
      </div>

      {/* Add Modal */}
      {showAddModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4 backdrop-blur-sm">
          <div className="w-full max-w-md rounded-2xl bg-surface p-6 shadow-xl">
            <div className="flex items-center justify-between mb-5">
              <h3 className="text-lg font-bold text-text-primary">Thêm tài liệu hệ thống</h3>
              <button onClick={() => setShowAddModal(false)} className="text-text-secondary hover:text-text-primary">
                <X className="h-5 w-5" />
              </button>
            </div>
            
            <form onSubmit={handleAddSubmit} className="space-y-4">
              <div>
                <label className="block text-sm font-medium text-text-secondary mb-1">Tên tài liệu</label>
                <input
                  required
                  type="text"
                  value={newTitle}
                  onChange={e => setNewTitle(e.target.value)}
                  className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm outline-none focus:border-primary focus:ring-1 focus:ring-primary"
                  placeholder="Nhập tên tài liệu..."
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-text-secondary mb-1">Tác giả</label>
                <input
                  required
                  type="text"
                  value={newAuthor}
                  onChange={e => setNewAuthor(e.target.value)}
                  className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm outline-none focus:border-primary focus:ring-1 focus:ring-primary"
                  placeholder="Người tạo / Phòng ban..."
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-text-secondary mb-1">Danh mục (Phân loại)</label>
                <input
                  required
                  type="text"
                  value={newCategory}
                  onChange={e => setNewCategory(e.target.value)}
                  className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm outline-none focus:border-primary focus:ring-1 focus:ring-primary"
                  placeholder="Ví dụ: Quy trình, Kỹ thuật..."
                />
              </div>
              
              <div className="pt-4 flex justify-end gap-3">
                <button
                  type="button"
                  onClick={() => setShowAddModal(false)}
                  className="rounded-lg px-4 py-2 text-sm font-medium text-text-secondary hover:bg-gray-100 dark:hover:bg-gray-800"
                >
                  Hủy
                </button>
                <button
                  type="submit"
                  className="rounded-lg bg-primary px-4 py-2 text-sm font-medium text-white shadow-sm hover:bg-primary-dark"
                >
                  Thêm mới
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
