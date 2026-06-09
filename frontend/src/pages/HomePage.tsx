import { Card, Badge, ProgressBar, Button, Tag } from '../components/ui';
import { BookOpen, TrendingUp, Award, Clock } from 'lucide-react';

const stats = [
  { label: 'Khóa học', value: '12', icon: <BookOpen className="h-5 w-5" />, color: 'text-secondary' },
  { label: 'Tiến trình', value: '68%', icon: <TrendingUp className="h-5 w-5" />, color: 'text-success' },
  { label: 'Thành tích', value: '24', icon: <Award className="h-5 w-5" />, color: 'text-warning' },
  { label: 'Giờ học', value: '156h', icon: <Clock className="h-5 w-5" />, color: 'text-primary' },
];

const courses = [
  { name: 'Cấu trúc dữ liệu & Giải thuật', progress: 85, status: 'success' as const, tags: ['DSA', 'Bắt buộc'] },
  { name: 'Lập trình hướng đối tượng', progress: 62, status: 'warning' as const, tags: ['OOP', 'Bắt buộc'] },
  { name: 'Cơ sở dữ liệu', progress: 45, status: 'info' as const, tags: ['Database', 'Bắt buộc'] },
  { name: 'Mạng máy tính', progress: 30, status: 'danger' as const, tags: ['Network', 'Tự chọn'] },
];

export default function HomePage() {
  return (
    <div className="space-y-6">
      {/* Welcome */}
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-text-primary">
          Xin chào, Nguyễn Văn A 👋
        </h1>
        <p className="mt-1 text-sm text-text-secondary leading-relaxed">
          Chào mừng bạn quay trở lại. Hãy tiếp tục lộ trình học tập của mình nhé!
        </p>
      </div>

      {/* Stats */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {stats.map((s) => (
          <Card key={s.label} hover>
            <div className="flex items-center gap-4">
              <div className={`flex h-11 w-11 items-center justify-center rounded-xl bg-gray-50 ${s.color}`}>
                {s.icon}
              </div>
              <div>
                <p className="text-2xl font-bold text-text-primary">{s.value}</p>
                <p className="text-xs text-text-secondary">{s.label}</p>
              </div>
            </div>
          </Card>
        ))}
      </div>

      {/* Courses */}
      <Card>
        <div className="mb-4 flex items-center justify-between">
          <h2 className="text-lg font-bold tracking-tight text-text-primary">Khóa học đang theo dõi</h2>
          <Button variant="ghost" size="sm">Xem tất cả</Button>
        </div>
        <div className="space-y-4">
          {courses.map((c) => (
            <div key={c.name} className="flex items-center gap-4 rounded-lg border border-border p-4 transition-colors hover:bg-gray-50/50">
              <div className="min-w-0 flex-1">
                <div className="flex items-center gap-2">
                  <p className="text-sm font-semibold text-text-primary">{c.name}</p>
                  <Badge variant={c.status}>
                    {c.progress >= 80 ? 'Tốt' : c.progress >= 50 ? 'Đang học' : c.progress >= 30 ? 'Chậm' : 'Cần cải thiện'}
                  </Badge>
                </div>
                <div className="mt-1.5 flex items-center gap-2">
                  {c.tags.map((t) => (
                    <Tag key={t} label={t} color={t === 'Bắt buộc' ? 'danger' : 'secondary'} />
                  ))}
                </div>
                <div className="mt-3">
                  <ProgressBar value={c.progress} showLabel size="sm" />
                </div>
              </div>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
}
