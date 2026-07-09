import { ArrowRight, BookOpen, GraduationCap, Library, Users } from 'lucide-react';
import { Link } from 'react-router-dom';

const sections = [
  {
    title: 'Tài liệu giáo viên',
    description: 'Giáo trình, bài giảng và tài liệu tham khảo được sắp xếp theo từng môn học.',
    path: '/library/teacher',
    icon: GraduationCap,
    color: 'bg-primary/10 text-primary',
    hover: 'hover:border-primary/30',
  },
  {
    title: 'Tài liệu học sinh',
    description: 'Bài làm, ghi chú và tài liệu học tập của học sinh theo từng môn học.',
    path: '/library/student',
    icon: Users,
    color: 'bg-secondary/10 text-secondary',
    hover: 'hover:border-secondary/30',
  },
];

export default function LibraryPage() {
  return (
    <div className="mx-auto max-w-5xl space-y-8 pb-12">
      <div className="rounded-3xl border border-border bg-surface p-7 shadow-soft sm:p-9">
        <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-primary/10 text-primary">
          <Library className="h-6 w-6" />
        </div>
        <h1 className="mt-5 text-3xl font-bold tracking-tight text-text-primary">Thư viện tài liệu</h1>
        <p className="mt-2 max-w-2xl text-sm leading-6 text-text-secondary">
          Chọn khu vực tài liệu phù hợp. Việc upload và quản lý file được thực hiện bên trong từng khu vực.
        </p>
      </div>

      <div className="grid gap-5 md:grid-cols-2">
        {sections.map(({ title, description, path, icon: Icon, color, hover }) => (
          <Link key={path} to={path} className={`group rounded-2xl border border-border bg-surface p-6 shadow-soft transition hover:-translate-y-1 hover:shadow-hover ${hover}`}>
            <div className={`flex h-12 w-12 items-center justify-center rounded-2xl ${color}`}><Icon className="h-6 w-6" /></div>
            <div className="mt-5 flex items-start justify-between gap-4">
              <div>
                <h2 className="text-xl font-bold text-text-primary">{title}</h2>
                <p className="mt-2 text-sm leading-6 text-text-secondary">{description}</p>
              </div>
              <ArrowRight className="mt-1 h-5 w-5 shrink-0 text-text-muted transition-transform group-hover:translate-x-1 group-hover:text-primary" />
            </div>
            <div className="mt-6 flex items-center gap-2 border-t border-border pt-4 text-sm font-semibold text-text-primary">
              <BookOpen className="h-4 w-4" /> Mở thư viện
            </div>
          </Link>
        ))}
      </div>
    </div>
  );
}
