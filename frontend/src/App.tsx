import { BrowserRouter, Routes, Route, Navigate, Outlet } from 'react-router-dom';
import Layout from './components/layout/Layout';
import HomePage from './pages/HomePage';
import SubjectListPage from './pages/SubjectListPage';
import QuizPage from './pages/QuizPage';
import ResultPage from './pages/ResultPage';
import StudyPlanPage from './pages/StudyPlanPage';
import DashboardPage from './pages/DashboardPage';
import LessonPage from './pages/lesson/LessonPage';
import ExamHistoryPage from './pages/ExamHistoryPage';
import SettingsPage from './pages/SettingsPage';
import LoginPage from './pages/LoginPage';
import RegisterPage from './pages/RegisterPage';
import LibraryPage from './pages/library/LibraryPage';
import TeacherDocsPage from './pages/library/TeacherDocsPage';
import StudentDocsPage from './pages/library/StudentDocsPage';
import StudyQuizPage from './pages/StudyQuizPage';
import { AuthProvider, useAuth } from './context/AuthContext';

// Áp dụng theme đã lưu trước khi render (tránh flash)
if (localStorage.getItem('theme') === 'dark') {
  document.documentElement.classList.add('dark');
}

const ProtectedRoute = () => {
  const { user, loading } = useAuth();

  if (loading) {
    return (
      <div className="flex h-screen w-screen items-center justify-center bg-background">
        <div className="text-center space-y-2">
          <div className="spinner mx-auto" />
          <p className="text-sm text-text-secondary font-medium">Đang tải cấu hình...</p>
        </div>
      </div>
    );
  }

  if (!user) {
    return <Navigate to="/login" replace />;
  }

  return <Outlet />;
};

function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />
          <Route element={<ProtectedRoute />}>
            <Route element={<Layout />}>
              <Route path="/" element={<HomePage />} />
              <Route path="/quiz" element={<SubjectListPage />} />
              <Route path="/quiz/:subjectId" element={<QuizPage />} />
              <Route path="/result/:subjectId" element={<ResultPage />} />
              <Route path="/competency-map" element={<SubjectListPage />} />
              <Route path="/study-plan" element={<StudyPlanPage />} />
              <Route path="/study-plan/:subjectId" element={<PlaceholderPage title="Lộ trình ôn tập" />} />
              <Route path="/study-quiz/:topicId" element={<StudyQuizPage />} />
              <Route path="/dashboard" element={<DashboardPage />} />
              <Route path="/lesson/:topicId" element={<LessonPage />} />
              <Route path="/exam-history" element={<ExamHistoryPage />} />
              <Route path="/settings" element={<SettingsPage />} />
              <Route path="/library" element={<LibraryPage />} />
              <Route path="/library/teacher" element={<TeacherDocsPage />} />
              <Route path="/library/student" element={<StudentDocsPage />} />
            </Route>
          </Route>
        </Routes>
      </AuthProvider>
    </BrowserRouter>
  );
}

function PlaceholderPage({ title }: { title: string }) {
  return (
    <div className="flex flex-col items-center justify-center py-20">
      <h1 className="text-3xl font-bold tracking-tight text-text-primary">{title}</h1>
      <p className="mt-2 text-text-secondary">Trang này đang được phát triển.</p>
    </div>
  );
}

export default App;
