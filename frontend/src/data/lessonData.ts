// ============================================================
// Mock Data — Bài Học: "SQL JOIN" (Cơ sở dữ liệu)
// ============================================================

// ── Types ──

export interface TheorySection {
  id: string;
  title: string;
  content: TheoryBlock[];
}

export type TheoryBlock =
  | { type: 'paragraph'; text: string }
  | { type: 'heading'; text: string }
  | { type: 'list'; items: string[] }
  | { type: 'code'; language: string; code: string }
  | { type: 'note'; variant: 'tip' | 'example'; text: string };

export interface Flashcard {
  id: string;
  front: string;
  back: string;
  example?: string;
}

export interface QuizOption {
  label: string;
  text: string;
}

export interface QuizQuestion {
  id: string;
  question: string;
  code?: string;
  options: QuizOption[];
  correctAnswer: string; // label: 'A','B','C','D'
  explanation: string;
}

export interface LessonData {
  id: string;
  subjectId: string;
  subjectName: string;
  topicName: string;
  icon: string;
  theorySections: TheorySection[];
  flashcards: Flashcard[];
  quizQuestions: QuizQuestion[];
}

// ── Mock Data ──

export const lessonData: LessonData = {
  id: 'lesson-sql-join',
  subjectId: 'co-so-du-lieu',
  subjectName: 'Cơ sở dữ liệu',
  topicName: 'SQL JOIN',
  icon: '🗄️',

  // ────────────────────────────────────────
  // Theory Sections
  // ────────────────────────────────────────
  theorySections: [
    {
      id: 'gioi-thieu',
      title: '1. Giới thiệu về JOIN',
      content: [
        {
          type: 'paragraph',
          text: 'JOIN là một trong những thao tác quan trọng nhất trong SQL, cho phép kết hợp dữ liệu từ hai hoặc nhiều bảng dựa trên điều kiện liên kết. Đây là nền tảng của mô hình cơ sở dữ liệu quan hệ.',
        },
        {
          type: 'note',
          variant: 'tip',
          text: 'JOIN hoạt động dựa trên nguyên tắc Cartesian Product (tích Descartes), sau đó lọc kết quả theo điều kiện ON. Hiểu rõ nguyên tắc này sẽ giúp bạn tối ưu truy vấn hiệu quả.',
        },
        {
          type: 'list',
          items: [
            'INNER JOIN — Chỉ lấy hàng khớp ở cả 2 bảng',
            'LEFT JOIN — Lấy tất cả hàng bảng trái + hàng khớp bảng phải',
            'RIGHT JOIN — Lấy tất cả hàng bảng phải + hàng khớp bảng trái',
            'FULL OUTER JOIN — Lấy tất cả hàng từ cả 2 bảng',
            'CROSS JOIN — Tích Descartes, mỗi hàng bảng A ghép với mỗi hàng bảng B',
          ],
        },
      ],
    },
    {
      id: 'inner-join',
      title: '2. INNER JOIN',
      content: [
        {
          type: 'paragraph',
          text: 'INNER JOIN trả về các hàng có dữ liệu khớp ở cả hai bảng. Đây là loại JOIN phổ biến nhất và cũng là mặc định khi bạn chỉ viết "JOIN" mà không chỉ rõ loại.',
        },
        {
          type: 'code',
          language: 'sql',
          code: `SELECT students.name, courses.title
FROM students
INNER JOIN enrollments ON students.id = enrollments.student_id
INNER JOIN courses ON enrollments.course_id = courses.id
WHERE courses.department = 'CS';`,
        },
        {
          type: 'note',
          variant: 'example',
          text: 'Ví dụ: Bảng students có 100 sinh viên, bảng enrollments có 250 bản ghi đăng ký. INNER JOIN sẽ chỉ trả về các sinh viên có ít nhất 1 đăng ký môn học. Sinh viên chưa đăng ký môn nào sẽ bị loại khỏi kết quả.',
        },
      ],
    },
    {
      id: 'left-right-join',
      title: '3. LEFT JOIN và RIGHT JOIN',
      content: [
        {
          type: 'paragraph',
          text: 'LEFT JOIN (hay LEFT OUTER JOIN) giữ tất cả hàng từ bảng bên trái. Nếu không có hàng khớp ở bảng bên phải, các cột của bảng phải sẽ là NULL.',
        },
        {
          type: 'code',
          language: 'sql',
          code: `-- Liệt kê TẤT CẢ sinh viên, kể cả chưa đăng ký môn nào
SELECT s.name, c.title AS course
FROM students s
LEFT JOIN enrollments e ON s.id = e.student_id
LEFT JOIN courses c ON e.course_id = c.id;`,
        },
        {
          type: 'note',
          variant: 'tip',
          text: 'Mẹo: Để tìm sinh viên CHƯA đăng ký môn nào, thêm WHERE e.student_id IS NULL. Kỹ thuật này gọi là "anti-join" và rất hữu ích trong thực tế.',
        },
        {
          type: 'paragraph',
          text: 'RIGHT JOIN là đối xứng của LEFT JOIN — giữ tất cả hàng từ bảng bên phải. Trong thực tế, RIGHT JOIN ít được sử dụng vì bạn có thể đổi thứ tự bảng và dùng LEFT JOIN thay thế.',
        },
      ],
    },
    {
      id: 'performance',
      title: '4. Tối ưu hiệu năng JOIN',
      content: [
        {
          type: 'paragraph',
          text: 'JOIN có thể rất tốn tài nguyên nếu không được tối ưu. Dưới đây là các kỹ thuật quan trọng để đảm bảo truy vấn JOIN chạy hiệu quả:',
        },
        {
          type: 'list',
          items: [
            'Luôn tạo INDEX trên các cột dùng trong điều kiện ON',
            'Lọc dữ liệu sớm bằng WHERE trước khi JOIN (nếu có thể)',
            'Tránh SELECT * — chỉ chọn cột cần thiết',
            'Sử dụng EXPLAIN ANALYZE để kiểm tra execution plan',
            'Cân nhắc denormalization nếu JOIN quá phức tạp và chậm',
          ],
        },
        {
          type: 'code',
          language: 'sql',
          code: `-- Tạo index để tối ưu JOIN
CREATE INDEX idx_enrollments_student ON enrollments(student_id);
CREATE INDEX idx_enrollments_course ON enrollments(course_id);

-- Kiểm tra execution plan
EXPLAIN ANALYZE
SELECT s.name, c.title
FROM students s
JOIN enrollments e ON s.id = e.student_id
JOIN courses c ON e.course_id = c.id;`,
        },
        {
          type: 'note',
          variant: 'example',
          text: 'Trong thực tế, một truy vấn JOIN 3 bảng với 1 triệu bản ghi mỗi bảng có thể chạy trong < 50ms nếu có index đúng, nhưng sẽ mất > 30 giây nếu không có index.',
        },
      ],
    },
  ],

  // ────────────────────────────────────────
  // Flashcards
  // ────────────────────────────────────────
  flashcards: [
    {
      id: 'fc-1',
      front: 'INNER JOIN trả về kết quả gì?',
      back: 'Chỉ trả về các hàng có dữ liệu khớp ở CẢ HAI bảng. Các hàng không có dữ liệu tương ứng sẽ bị loại bỏ.',
      example: 'students INNER JOIN enrollments → Chỉ sinh viên đã đăng ký ít nhất 1 môn',
    },
    {
      id: 'fc-2',
      front: 'Sự khác biệt giữa LEFT JOIN và INNER JOIN?',
      back: 'LEFT JOIN giữ tất cả hàng từ bảng bên trái, điền NULL cho cột bảng phải nếu không khớp. INNER JOIN chỉ giữ hàng khớp ở cả 2 bảng.',
    },
    {
      id: 'fc-3',
      front: '"Anti-join" là kỹ thuật gì?',
      back: 'Dùng LEFT JOIN kết hợp WHERE ... IS NULL để tìm các hàng ở bảng trái KHÔNG có bản ghi tương ứng ở bảng phải.',
      example: 'LEFT JOIN enrollments e ON ... WHERE e.id IS NULL → Tìm sinh viên chưa đăng ký môn nào',
    },
    {
      id: 'fc-4',
      front: 'CROSS JOIN hoạt động như thế nào?',
      back: 'Tạo tích Descartes — ghép MỖI hàng bảng A với MỖI hàng bảng B. Nếu bảng A có m hàng, bảng B có n hàng → kết quả có m × n hàng.',
    },
    {
      id: 'fc-5',
      front: 'Tại sao cần INDEX trên cột JOIN?',
      back: 'Không có INDEX, database phải quét toàn bộ bảng (full table scan) cho mỗi hàng. Với INDEX, tra cứu chỉ mất O(log n) thay vì O(n).',
      example: 'CREATE INDEX idx_student ON enrollments(student_id);',
    },
    {
      id: 'fc-6',
      front: 'FULL OUTER JOIN khác gì LEFT JOIN?',
      back: 'FULL OUTER JOIN giữ TẤT CẢ hàng từ CẢ HAI bảng. LEFT JOIN chỉ giữ tất cả hàng bảng trái. Cả hai đều điền NULL cho phần không khớp.',
    },
  ],

  // ────────────────────────────────────────
  // Quiz Questions
  // ────────────────────────────────────────
  quizQuestions: [
    {
      id: 'q-1',
      question: 'Loại JOIN nào trả về tất cả hàng từ bảng bên trái, kể cả khi không có hàng khớp ở bảng bên phải?',
      options: [
        { label: 'A', text: 'INNER JOIN' },
        { label: 'B', text: 'LEFT JOIN' },
        { label: 'C', text: 'CROSS JOIN' },
        { label: 'D', text: 'SELF JOIN' },
      ],
      correctAnswer: 'B',
      explanation: 'LEFT JOIN (LEFT OUTER JOIN) giữ tất cả hàng từ bảng bên trái. Nếu không tìm thấy hàng khớp ở bảng phải, các cột bảng phải sẽ có giá trị NULL.',
    },
    {
      id: 'q-2',
      question: 'Cho 2 bảng: products (5 hàng) và categories (3 hàng). CROSS JOIN giữa chúng trả về bao nhiêu hàng?',
      options: [
        { label: 'A', text: '5 hàng' },
        { label: 'B', text: '8 hàng' },
        { label: 'C', text: '15 hàng' },
        { label: 'D', text: '3 hàng' },
      ],
      correctAnswer: 'C',
      explanation: 'CROSS JOIN tạo tích Descartes: mỗi hàng bảng A ghép với mỗi hàng bảng B. Kết quả = 5 × 3 = 15 hàng.',
    },
    {
      id: 'q-3',
      question: 'Để tìm sinh viên CHƯA đăng ký môn học nào, kỹ thuật nào phù hợp nhất?',
      code: `SELECT s.name
FROM students s
___________________
WHERE e.student_id IS NULL;`,
      options: [
        { label: 'A', text: 'INNER JOIN enrollments e ON s.id = e.student_id' },
        { label: 'B', text: 'LEFT JOIN enrollments e ON s.id = e.student_id' },
        { label: 'C', text: 'RIGHT JOIN enrollments e ON s.id = e.student_id' },
        { label: 'D', text: 'CROSS JOIN enrollments e' },
      ],
      correctAnswer: 'B',
      explanation: 'Kỹ thuật "anti-join": dùng LEFT JOIN để giữ tất cả sinh viên, sau đó WHERE e.student_id IS NULL lọc ra những người không có bản ghi đăng ký nào.',
    },
    {
      id: 'q-4',
      question: 'Cách nào hiệu quả nhất để tối ưu hiệu năng truy vấn JOIN?',
      options: [
        { label: 'A', text: 'Dùng SELECT * để lấy tất cả dữ liệu' },
        { label: 'B', text: 'Tạo INDEX trên cột được dùng trong điều kiện ON' },
        { label: 'C', text: 'Luôn dùng FULL OUTER JOIN thay vì INNER JOIN' },
        { label: 'D', text: 'Tránh sử dụng WHERE cùng với JOIN' },
      ],
      correctAnswer: 'B',
      explanation: 'INDEX trên cột JOIN giúp database tìm kiếm nhanh O(log n) thay vì quét toàn bộ bảng O(n). Đây là bước tối ưu quan trọng nhất.',
    },
    {
      id: 'q-5',
      question: 'Khi INNER JOIN hai bảng, nếu một hàng ở bảng A không có hàng khớp ở bảng B thì điều gì xảy ra?',
      options: [
        { label: 'A', text: 'Hàng đó vẫn xuất hiện với giá trị NULL ở cột bảng B' },
        { label: 'B', text: 'Hàng đó bị loại khỏi kết quả' },
        { label: 'C', text: 'Query bị lỗi' },
        { label: 'D', text: 'Hàng đó xuất hiện với giá trị 0 ở cột bảng B' },
      ],
      correctAnswer: 'B',
      explanation: 'INNER JOIN chỉ trả về hàng có dữ liệu khớp ở CẢ HAI bảng. Hàng không khớp sẽ bị loại hoàn toàn khỏi kết quả.',
    },
  ],
};
