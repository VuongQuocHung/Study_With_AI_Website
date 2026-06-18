import { useNavigate } from 'react-router-dom';
import { SUBJECTS } from '../data/quizData';
import { Card, Badge, Button } from '../components/ui';
import {
  Clock,
  FileQuestion,
  ArrowRight,
  BarChart3,
  Sparkles,
} from 'lucide-react';

const difficultyVariant = {
  'Cơ bản': 'success' as const,
  'Trung bình': 'warning' as const,
  'Nâng cao': 'danger' as const,
};

export default function SubjectListPage() {
  const navigate = useNavigate();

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
              Đánh giá năng lực đầu vào
            </h1>
            <p className="text-sm text-text-secondary leading-relaxed">
              Chọn một môn học để bắt đầu bài kiểm tra đánh giá năng lực. Kết quả sẽ giúp hệ thống xây dựng lộ trình học tập phù hợp.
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
            <p className="text-xl font-bold text-text-primary">{SUBJECTS.length}</p>
            <p className="text-xs text-text-secondary">Môn cần đánh giá</p>
          </div>
        </div>
        <div className="flex items-center gap-3 rounded-xl border border-border bg-surface p-4">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-success/10">
            <BarChart3 className="h-5 w-5 text-success" />
          </div>
          <div>
            <p className="text-xl font-bold text-text-primary">
              {SUBJECTS.reduce((s, sub) => s + sub.questionCount, 0)}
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
              {SUBJECTS.reduce((s, sub) => s + sub.duration, 0)} phút
            </p>
            <p className="text-xs text-text-secondary">Tổng thời gian ước tính</p>
          </div>
        </div>
      </div>

      {/* Subject Cards */}
      <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
        {SUBJECTS.map((subject) => (
          <Card
            key={subject.id}
            padding="lg"
            hover
            className="group relative overflow-hidden"
          >
            {/* Color accent bar */}
            <div
              className={`absolute left-0 top-0 h-full w-1 rounded-l-xl ${
                subject.color === 'info' ? 'bg-info' :
                subject.color === 'success' ? 'bg-success' :
                subject.color === 'danger' ? 'bg-danger' :
                subject.color === 'warning' ? 'bg-warning' :
                'bg-secondary'
              }`}
            />

            <div className="flex items-start gap-4">
              {/* Icon */}
              <div className="flex h-14 w-14 flex-shrink-0 items-center justify-center rounded-2xl bg-gray-50 text-2xl transition-transform duration-200 group-hover:scale-110">
                {subject.icon}
              </div>

              {/* Content */}
              <div className="min-w-0 flex-1">
                <div className="flex items-center gap-2 mb-1">
                  <h3 className="text-base font-bold text-text-primary truncate">
                    {subject.name}
                  </h3>
                  <Badge variant={difficultyVariant[subject.difficulty]}>
                    {subject.difficulty}
                  </Badge>
                </div>

                <p className="text-sm text-text-secondary leading-relaxed line-clamp-2 mb-4">
                  {subject.description}
                </p>

                {/* Meta info */}
                <div className="flex items-center gap-4 mb-4 text-xs text-text-secondary">
                  <span className="flex items-center gap-1.5">
                    <FileQuestion className="h-3.5 w-3.5" />
                    {subject.questionCount} câu hỏi
                  </span>
                  <span className="flex items-center gap-1.5">
                    <Clock className="h-3.5 w-3.5" />
                    {subject.duration} phút
                  </span>
                </div>

                {/* CTA Button */}
                <Button
                  variant="primary"
                  size="sm"
                  onClick={() => navigate(`/quiz/${subject.id}`)}
                  className="group/btn"
                >
                  Bắt đầu làm bài
                  <ArrowRight className="h-4 w-4 transition-transform group-hover/btn:translate-x-0.5" />
                </Button>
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
