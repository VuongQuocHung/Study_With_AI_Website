import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { Card, Badge, Button, EmptyState } from '../components/ui';
import { fetchExamHistory } from '../api/assessment';
import type { ExamHistoryItem } from '../api/assessment';
import { FileText, Award, Calendar, Clock, Loader2, TrendingUp } from 'lucide-react';
import { format, parseISO } from 'date-fns';

// Ánh xạ ID từ database sang ID tương ứng trên Frontend
const idMap: Record<string, string> = {
  'dsa': 'thuat-toan',
  'oop': 'lap-trinh-oop',
  'network': 'mang-may-tinh',
  'os': 'he-dieu-hanh',
  'database': 'co-so-du-lieu'
};

export default function ExamHistoryPage() {
  const navigate = useNavigate();
  const [history, setHistory] = useState<ExamHistoryItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // 1. Gọi API lấy lịch sử làm bài khi truy cập trang
  useEffect(() => {
    fetchExamHistory()
      .then((data) => {
        setHistory(data);
      })
      .catch((err) => {
        console.error(err);
        setError(err.message || 'Có lỗi xảy ra khi tải lịch sử làm bài.');
      })
      .finally(() => {
        setLoading(false);
      });
  }, []);

  // 2. Tính toán các chỉ số thống kê tổng quan
  const totalAttempts = history.length;
  
  // Điểm số trung bình (quy đổi từ hệ số 0-1 sang thang điểm 10)
  const averageScore = totalAttempts > 0
    ? (history.reduce((sum, item) => sum + item.score, 0) / totalAttempts) * 10
    : 0;

  // Tỉ lệ chính xác trung bình (%)
  const averageAccuracy = totalAttempts > 0
    ? (history.reduce((sum, item) => sum + item.accuracy, 0) / totalAttempts) * 100
    : 0;

  // Hàm định dạng thời gian làm bài từ mili giây sang chuỗi "phút giây"
  function formatDuration(ms: number) {
    if (!ms || ms <= 0) return '0 giây';
    const minutes = Math.floor(ms / 60000);
    const seconds = Math.floor((ms % 60000) / 1000);
    if (minutes > 0) {
      return `${minutes} phút ${seconds} giây`;
    }
    return `${seconds} giây`;
  }

  // Hàm xác định màu sắc hiển thị cho điểm số
  function getScoreBadgeVariant(score: number): 'success' | 'warning' | 'danger' {
    if (score >= 0.8) return 'success';
    if (score >= 0.5) return 'warning';
    return 'danger';
  }

  // ── 3. Trạng thái Đang tải dữ liệu ──
  if (loading) {
    return (
      <div className="flex flex-col items-center justify-center py-24 text-center">
        <Loader2 className="h-8 w-8 animate-spin text-primary mb-4" />
        <p className="text-sm text-text-secondary">Đang tải lịch sử làm bài thi của bạn...</p>
      </div>
    );
  }

  // ── 4. Trạng thái Gặp lỗi khi gọi API ──
  if (error) {
    return (
      <div className="mx-auto max-w-lg flex flex-col items-center justify-center py-20 text-center">
        <span className="text-5xl mb-4">⚠️</span>
        <h2 className="text-xl font-bold text-text-primary mb-2">Không thể tải dữ liệu</h2>
        <p className="text-sm text-text-secondary mb-6">{error}</p>
        <Button variant="primary" onClick={() => window.location.reload()}>
          Tải lại trang
        </Button>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-5xl pb-8">
      {/* Tiêu đề trang */}
      <div className="mb-8 flex items-center gap-3">
        <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-primary/10">
          <FileText className="h-5 w-5 text-primary" />
        </div>
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-text-primary">
            Lịch sử làm bài thi
          </h1>
          <p className="text-sm text-text-secondary leading-relaxed">
            Xem lại các lượt làm bài kiểm tra và bài luyện tập bạn đã hoàn thành
          </p>
        </div>
      </div>

      {/* ── 5. Trạng thái Trống (Chưa có lịch sử) ── */}
      {totalAttempts === 0 ? (
        <Card className="py-12">
          <EmptyState
            title="Chưa có lịch sử làm bài thi"
            description="Bạn chưa thực hiện bài thi hoặc bài luyện tập nào. Hãy bắt đầu ngay để đánh giá năng lực của mình!"
            action={{
              label: 'Làm bài thi ngay',
              onClick: () => navigate('/quiz'),
            }}
          />
        </Card>
      ) : (
        <>
          {/* Các thẻ thống kê tổng quan */}
          <div className="mb-8 grid grid-cols-1 gap-4 sm:grid-cols-3">
            {/* Lượt thi */}
            <Card hover className="flex items-center gap-4">
              <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-secondary/10">
                <FileText className="h-6 w-6 text-secondary" />
              </div>
              <div>
                <p className="text-2xl font-extrabold text-text-primary">{totalAttempts}</p>
                <p className="text-xs text-text-secondary font-medium">📝 Tổng số lượt làm bài</p>
              </div>
            </Card>

            {/* Điểm trung bình */}
            <Card hover className="flex items-center gap-4">
              <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-primary/10">
                <Award className="h-6 w-6 text-primary" />
              </div>
              <div>
                <p className="text-2xl font-extrabold text-text-primary">{Number(averageScore.toFixed(2))} điểm</p>
                <p className="text-xs text-text-secondary font-medium">🏆 Điểm số trung bình</p>
              </div>
            </Card>

            {/* Tỉ lệ đúng trung bình */}
            <Card hover className="flex items-center gap-4">
              <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-success/10">
                <TrendingUp className="h-6 w-6 text-success" />
              </div>
              <div>
                <p className="text-2xl font-extrabold text-text-primary">{averageAccuracy.toFixed(0)}%</p>
                <p className="text-xs text-text-secondary font-medium">📈 Tỉ lệ chính xác trung bình</p>
              </div>
            </Card>
          </div>

          <Card padding="sm" className="!p-0 overflow-hidden">
            <div className="border-b border-border px-6 py-4">
              <h2 className="text-base font-bold text-text-primary">Lịch sử chi tiết</h2>
            </div>

            {/* Giao diện Desktop dạng Bảng */}
            <div className="hidden md:block overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-border bg-gray-50/50 text-xs font-semibold text-text-secondary uppercase">
                    <th className="px-6 py-3.5">Môn học / Bài thi</th>
                    <th className="px-6 py-3.5">Lượt thi</th>
                    <th className="px-6 py-3.5">Ngày nộp</th>
                    <th className="px-6 py-3.5">Thời gian làm</th>
                    <th className="px-6 py-3.5">Số câu đúng</th>
                    <th className="px-6 py-3.5 text-right">Điểm số</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border text-sm text-text-primary">
                  {history.map((item) => (
                    <tr
                      key={item.id}
                      className="hover:bg-gray-50/30 transition-colors cursor-pointer"
                      onClick={() => navigate(`/result/${idMap[item.courseId] || item.courseId}?attemptId=${item.id}`)}
                    >
                      <td className="px-6 py-4">
                        <div className="font-semibold text-text-primary">{item.examName}</div>
                        <div className="text-xs text-text-secondary mt-0.5">{item.courseName}</div>
                      </td>
                      <td className="px-6 py-4">
                        <Badge variant="info">Lượt #{item.attemptNumber}</Badge>
                      </td>
                      <td className="px-6 py-4 text-text-secondary">
                        <div className="flex items-center gap-1.5 text-xs">
                          <Calendar className="h-3.5 w-3.5" />
                          {format(parseISO(item.submittedAt), 'dd/MM/yyyy HH:mm')}
                        </div>
                      </td>
                      <td className="px-6 py-4 text-text-secondary">
                        <div className="flex items-center gap-1.5 text-xs">
                          <Clock className="h-3.5 w-3.5" />
                          {formatDuration(item.durationMs)}
                        </div>
                      </td>
                      <td className="px-6 py-4 text-text-secondary">
                        <span className="font-semibold text-text-primary">{item.correctCount}</span>/{item.totalQuestions} câu
                      </td>
                      <td className="px-6 py-4 text-right">
                        <Badge variant={getScoreBadgeVariant(item.score)}>
                          {Number((item.score * 10).toFixed(2))} điểm
                        </Badge>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {/* Giao diện Mobile dạng Danh sách Card xếp chồng */}
            <div className="block md:hidden divide-y divide-border">
              {history.map((item) => (
                <div
                  key={item.id}
                  className="p-5 hover:bg-gray-50/30 transition-colors cursor-pointer"
                  onClick={() => navigate(`/result/${idMap[item.courseId] || item.courseId}?attemptId=${item.id}`)}
                >
                  <div className="flex items-start justify-between gap-3 mb-2">
                    <div>
                      <h3 className="text-sm font-bold text-text-primary leading-tight">{item.examName}</h3>
                      <p className="text-xs text-text-secondary mt-0.5">{item.courseName}</p>
                    </div>
                    <Badge variant={getScoreBadgeVariant(item.score)}>
                      {Number((item.score * 10).toFixed(2))} điểm
                    </Badge>
                  </div>
                  
                  <div className="mt-3 flex flex-wrap gap-y-2 gap-x-4 text-xs text-text-secondary">
                    <span className="flex items-center gap-1">
                      <Calendar className="h-3.5 w-3.5" />
                      {format(parseISO(item.submittedAt), 'dd/MM/yyyy HH:mm')}
                    </span>
                    <span className="flex items-center gap-1">
                      <Clock className="h-3.5 w-3.5" />
                      {formatDuration(item.durationMs)}
                    </span>
                    <span>
                      Đúng: <strong className="text-text-primary">{item.correctCount}</strong>/{item.totalQuestions} câu
                    </span>
                    <Badge variant="info" className="py-0 px-1.5 h-4.5">Lượt #{item.attemptNumber}</Badge>
                  </div>
                </div>
              ))}
            </div>
          </Card>
        </>
      )}
    </div>
  );
}
