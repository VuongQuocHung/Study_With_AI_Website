import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { Card, Badge, Button, Tag } from '../components/ui';
import { SUBJECTS } from '../data/quizData';
import {
  Clock,
  FileQuestion,
  ArrowRight,
  BarChart3,
  Sparkles,
} from 'lucide-react';

const BACKEND_URL = import.meta.env.VITE_BACKEND_URL || 'http://localhost:8000';
const COURSE_LIST_CACHE_KEY = 'subject_courses:list';
const COURSE_LIST_CACHE_TTL_MS = 15 * 60 * 1000;

interface TimedCacheEntry<T> {
  cached_at: number;
  data: T;
}

const difficultyVariant = {
  'Cơ bản': 'success' as const,
  'Trung bình': 'warning' as const,
  'Nâng cao': 'danger' as const,
};

// Ánh xạ ID từ database sang ID tương ứng trên Frontend
const idMap: Record<string, string> = {
  'dsa': 'thuat-toan',
  'oop': 'lap-trinh-oop',
  'network': 'mang-may-tinh',
  'os': 'he-dieu-hanh',
  'database': 'co-so-du-lieu'
};

function loadCachedCourses(): any[] | null {
  try {
    const raw = localStorage.getItem(COURSE_LIST_CACHE_KEY);
    if (!raw) return null;

    const entry = JSON.parse(raw) as TimedCacheEntry<any[]>;
    if (!entry?.data || typeof entry.cached_at !== 'number') return null;
    if (Date.now() - entry.cached_at >= COURSE_LIST_CACHE_TTL_MS) return null;

    return entry.data;
  } catch {
    return null;
  }
}

function saveCachedCourses(data: any[]) {
  try {
    localStorage.setItem(COURSE_LIST_CACHE_KEY, JSON.stringify({ cached_at: Date.now(), data }));
  } catch {
    // Cache chỉ tối ưu UX, lỗi storage không nên chặn người dùng.
  }
}

export default function SubjectListPage() {
  const navigate = useNavigate();
  const [courses, setCourses] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [expandedCourses, setExpandedCourses] = useState<Record<string, boolean>>({});
  // Trạng thái lưu kỳ thi được chọn của từng môn học (mặc định là 'assessment')
  const [selectedExams, setSelectedExams] = useState<Record<string, string>>({});

  useEffect(() => {
    // Hàm gọi API lấy danh sách môn học từ backend
    const fetchCourses = async () => {
      try {
        const cached = loadCachedCourses();
        const data = cached || (await fetch(`${BACKEND_URL}/courses`, {
          credentials: 'include'
        }).then((res) => {
          if (!res.ok) throw new Error(`Không tải được danh sách môn học (${res.status})`);
          return res.json();
        }));

        if (!cached) saveCachedCourses(data);

        // Map thông tin từ cơ sở dữ liệu với metadata tĩnh ở Frontend để hiển thị đúng giao diện (icon, màu sắc, độ khó)
        const mappedData = data.map((backendCourse: any) => {
          const frontendId = idMap[backendCourse._id] || backendCourse._id;
          const frontendSubject = SUBJECTS.find(s => s.id === frontendId);
          return {
            ...backendCourse,
            id: frontendId,
            icon: frontendSubject ? frontendSubject.icon : '📚',
            color: frontendSubject ? frontendSubject.color : 'info',
            difficulty: frontendSubject ? frontendSubject.difficulty : 'Trung bình',
            description: frontendSubject ? frontendSubject.description : ''
          };
        });

        setCourses(mappedData);
      } catch (error) {
        console.error("Lỗi khi tải môn học từ API:", error);
      } finally {
        setLoading(false);
      }
    };
    fetchCourses();
  }, []);

  if (loading) {
    return <div className="p-8 text-center">Đang tải dữ liệu...</div>;
  }

  return (
    <div className="mx-auto max-w-5xl pb-8">
      {/* Hero Header */}
      <div className="mb-8">
        <div className="flex items-center gap-3 mb-2">
          <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-primary/10">
            <Sparkles className="h-5 w-5 text-primary" />
          </div>
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-text-primary">
              Đánh giá năng lực môn học
            </h1>
            <p className="text-sm text-text-secondary leading-relaxed">
              Chọn môn học và hình thức kiểm tra dưới đây để đánh giá năng lực của bạn.
            </p>
          </div>
        </div>
      </div>

      {/* Stats Overview */}
      <div className="mb-8 grid grid-cols-1 gap-4 sm:grid-cols-3">
        <div className="flex items-center gap-3 rounded-xl border border-border bg-surface p-4">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-secondary/10">
            <FileQuestion className="h-5 w-5 text-secondary" />
          </div>
          <div>
            <p className="text-xl font-bold text-text-primary">{courses.length}</p>
            <p className="text-xs text-text-secondary">Môn cần đánh giá</p>
          </div>
        </div>
        <div className="flex items-center gap-3 rounded-xl border border-border bg-surface p-4">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-success/10">
            <BarChart3 className="h-5 w-5 text-success" />
          </div>
          <div>
            <p className="text-xl font-bold text-text-primary">
              {courses.reduce((s, sub) => s + (sub.questionCount || 0), 0)}
            </p>
            <p className="text-xs text-text-secondary">Tổng số câu hỏi</p>
          </div>
        </div>
        <div className="flex items-center gap-3 rounded-xl border border-border bg-surface p-4">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-warning/10">
            <Clock className="h-5 w-5 text-warning" />
          </div>
          <div>
            <p className="text-xl font-bold text-text-primary">
              {courses.reduce((s, sub) => s + (sub.duration || 0), 0)} phút
            </p>
            <p className="text-xs text-text-secondary">Tổng thời gian ước tính</p>
          </div>
        </div>
      </div>

      {/* Subject Cards */}
      <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
        {courses.map((subject) => (
          <Card
            key={subject.id}
            padding="lg"
            hover
            className="group relative overflow-hidden flex flex-col h-full"
          >
            {/* Color accent bar */}
            <div
              className={`absolute left-0 top-0 h-full w-1 rounded-l-xl ${subject.color === 'info' ? 'bg-info' :
                subject.color === 'success' ? 'bg-success' :
                  subject.color === 'danger' ? 'bg-danger' :
                    subject.color === 'warning' ? 'bg-warning' :
                      'bg-secondary'
                }`}
            />

            <div className="flex items-start gap-4 flex-1">
              {/* Icon */}
              <div className="flex h-14 w-14 flex-shrink-0 items-center justify-center rounded-2xl bg-gray-50 text-2xl transition-transform duration-200 group-hover:scale-110">
                {subject.icon}
              </div>

              {/* Content */}
              <div className="min-w-0 flex-1 flex flex-col h-full">
                <div className="flex items-center gap-2 mb-1">
                  <h3 className="text-base font-bold text-text-primary truncate">
                    {subject.name}
                  </h3>
                  {subject.difficulty && (
                    <Badge variant={difficultyVariant[subject.difficulty as keyof typeof difficultyVariant] || 'success'}>
                      {subject.difficulty}
                    </Badge>
                  )}
                </div>

                {/* Danh sách các chủ đề (topics) của môn học */}
                <div className="flex flex-wrap gap-1.5 mb-4 mt-2">
                  {(expandedCourses[subject.id] ? subject.topics : subject.topics?.slice(0, 6))?.map((topic: string, index: number) => (
                    <Tag
                      key={index}
                      color={subject.color || 'info'}
                      label={topic} // Component Tag nhận prop 'label' thay vì 'children'
                    />
                  ))}
                  {subject.topics && subject.topics.length > 6 && (
                    <button
                      onClick={(e) => {
                        e.stopPropagation();
                        setExpandedCourses(prev => ({ ...prev, [subject.id]: !prev[subject.id] }));
                      }}
                      className={`inline-flex items-center rounded-md border px-2 py-0.5 text-xs font-semibold transition-colors cursor-pointer ${subject.color === 'success' ? 'border-success/20 bg-success/5 text-success hover:bg-success/10' :
                        subject.color === 'danger' ? 'border-danger/20 bg-danger/5 text-danger hover:bg-danger/10' :
                          subject.color === 'warning' ? 'border-warning/20 bg-warning/5 text-warning hover:bg-warning/10' :
                            subject.color === 'secondary' ? 'border-secondary/20 bg-secondary/5 text-secondary hover:bg-secondary/10' :
                              'border-info/20 bg-info/5 text-info hover:bg-info/10'
                        }`}
                    >
                      {expandedCourses[subject.id] ? 'Thu gọn' : `Xem thêm +${subject.topics.length - 6}`}
                    </button>
                  )}
                </div>

                {/* Lựa chọn hình thức kiểm tra (Kì thi cụ thể) */}
                {(() => {
                  const selectedId = selectedExams[subject.id] || (subject.exams && subject.exams.length > 0 ? subject.exams[0].id : '');
                  return (
                    <>
                      {subject.exams && subject.exams.length > 0 ? (
                        <div className="mb-4 space-y-2 mt-auto">
                          <p className="text-xs font-bold text-text-secondary uppercase tracking-wider">Chọn hình thức làm bài:</p>
                          <div className="space-y-2">
                            {/* Các lựa chọn kỳ thi thực tế từ Database */}
                            {subject.exams.map((exam: any, idx: number) => (
                              <label
                                key={exam.id || idx}
                                className={`flex items-start gap-2.5 bg-surface-hover rounded-lg p-2.5 border cursor-pointer transition-all hover:bg-surface-hover/80 ${selectedId === exam.id ? 'border-primary bg-primary/5 shadow-sm' : 'border-border/50'
                                  }`}
                              >
                                <input
                                  type="radio"
                                  name={`exam-select-${subject.id}`}
                                  checked={selectedId === exam.id}
                                  onChange={() => setSelectedExams(prev => ({ ...prev, [subject.id]: exam.id }))}
                                  className="mt-0.5 h-3.5 w-3.5 text-primary focus:ring-primary border-gray-300 cursor-pointer"
                                />
                                <div className="flex-1 min-w-0">
                                  <span className="text-xs font-semibold text-text-primary block truncate">{exam.name}</span>
                                  <div className="flex items-center gap-2 mt-1 text-[10px] text-text-secondary">
                                    <span className="flex items-center gap-0.5">
                                      <FileQuestion className="h-3 w-3" />
                                      {exam.questionCount} câu
                                    </span>
                                    <span>•</span>
                                    <span className="flex items-center gap-0.5">
                                      <Clock className="h-3 w-3" />
                                      {exam.duration} phút
                                    </span>
                                  </div>
                                </div>
                              </label>
                            ))}
                          </div>
                        </div>
                      ) : (
                        // Đối với các môn chưa có kỳ thi nào trong DB
                        <div className="mt-auto mb-4">
                          <p className="text-xs text-text-secondary leading-relaxed">
                            Môn học này hiện chưa có kỳ thi chính thức nào.
                          </p>
                        </div>
                      )}

                      {/* Nút bấm để chuyển sang trang làm bài thi */}
                      <Button
                        variant="primary"
                        size="sm"
                        disabled={!selectedId}
                        onClick={() => {
                          navigate(`/quiz/${subject.id}?examId=${selectedId}`);
                        }}
                        className="group/btn mt-4 w-full"
                      >
                        Bắt đầu làm bài
                        <ArrowRight className="h-4 w-4 transition-transform group-hover/btn:translate-x-0.5" />
                      </Button>
                    </>
                  );
                })()}
              </div>
            </div>
          </Card>
        ))}
      </div>

      {/* Footer Note */}
      <div className="mt-8 rounded-xl border border-info/20 bg-info/5 p-4">
        <p className="text-sm text-info leading-relaxed">
          <strong>💡 Lưu ý:</strong> Kết quả đánh giá sẽ được sử dụng để xây dựng{' '}
          <strong>Bản đồ năng lực</strong> và <strong>Lộ trình ôn tập cá nhân hóa</strong>{' '}
          cho bạn. Hãy làm bài nghiêm túc để nhận kết quả chính xác nhất.
        </p>
      </div>
    </div>
  );
}
