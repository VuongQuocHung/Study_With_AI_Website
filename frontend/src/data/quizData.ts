// ============================================================
// Mock Data — Câu hỏi theo từng môn học
// ============================================================

export interface Question {
  id: number;
  content: string;
  code?: string;
  options: { label: string; text: string }[];
}

export interface Subject {
  id: string;
  name: string;
  description: string;
  icon: string;        // emoji
  color: string;       // tailwind color key
  questionCount: number;
  duration: number;    // phút
  difficulty: 'Cơ bản' | 'Trung bình' | 'Nâng cao';
  questions: Question[];
}

// ────────────────────────────────────────────────────────────
// 1. Mạng máy tính
// ────────────────────────────────────────────────────────────
const networkQuestions: Question[] = [
  {
    id: 1,
    content: 'Trong mô hình OSI, tầng nào chịu trách nhiệm định tuyến (routing) các gói tin giữa các mạng khác nhau?',
    options: [
      { label: 'A', text: 'Tầng Vật lý (Physical Layer)' },
      { label: 'B', text: 'Tầng Liên kết dữ liệu (Data Link Layer)' },
      { label: 'C', text: 'Tầng Mạng (Network Layer)' },
      { label: 'D', text: 'Tầng Vận chuyển (Transport Layer)' },
    ],
  },
  {
    id: 2,
    content: 'Giao thức nào hoạt động ở tầng Transport và cung cấp kết nối tin cậy, đảm bảo dữ liệu đến đúng thứ tự?',
    options: [
      { label: 'A', text: 'UDP (User Datagram Protocol)' },
      { label: 'B', text: 'TCP (Transmission Control Protocol)' },
      { label: 'C', text: 'ICMP (Internet Control Message Protocol)' },
      { label: 'D', text: 'ARP (Address Resolution Protocol)' },
    ],
  },
  {
    id: 3,
    content: 'Subnet mask 255.255.255.192 (/26) chia một mạng lớp C thành bao nhiêu subnet?',
    options: [
      { label: 'A', text: '2 subnet, mỗi subnet 128 host' },
      { label: 'B', text: '4 subnet, mỗi subnet 62 host' },
      { label: 'C', text: '8 subnet, mỗi subnet 30 host' },
      { label: 'D', text: '16 subnet, mỗi subnet 14 host' },
    ],
  },
  {
    id: 4,
    content: 'Thiết bị mạng nào hoạt động ở tầng 2 (Data Link Layer) và sử dụng bảng MAC address để chuyển tiếp frame?',
    options: [
      { label: 'A', text: 'Router' },
      { label: 'B', text: 'Hub' },
      { label: 'C', text: 'Switch' },
      { label: 'D', text: 'Modem' },
    ],
  },
  {
    id: 5,
    content: 'Trong quá trình bắt tay 3 bước (3-way handshake) của TCP, thứ tự các gói tin trao đổi là gì?',
    options: [
      { label: 'A', text: 'SYN → ACK → SYN-ACK' },
      { label: 'B', text: 'SYN → SYN-ACK → ACK' },
      { label: 'C', text: 'ACK → SYN → SYN-ACK' },
      { label: 'D', text: 'SYN-ACK → SYN → ACK' },
    ],
  },
  {
    id: 6,
    content: 'DNS (Domain Name System) hoạt động chủ yếu trên giao thức và port nào?',
    options: [
      { label: 'A', text: 'TCP port 80' },
      { label: 'B', text: 'UDP port 53' },
      { label: 'C', text: 'TCP port 443' },
      { label: 'D', text: 'UDP port 67' },
    ],
  },
];

// ────────────────────────────────────────────────────────────
// 2. Cơ sở dữ liệu
// ────────────────────────────────────────────────────────────
const databaseQuestions: Question[] = [
  {
    id: 1,
    content: 'Cho bảng `students(id, name, gpa)`. Câu truy vấn SQL nào sau đây trả về tên sinh viên có GPA cao nhất?',
    code: `SELECT name FROM students\nWHERE gpa = (SELECT MAX(gpa) FROM students);`,
    options: [
      { label: 'A', text: 'Câu truy vấn trên đúng và trả về kết quả mong muốn' },
      { label: 'B', text: 'Câu truy vấn bị lỗi cú pháp do thiếu GROUP BY' },
      { label: 'C', text: 'Câu truy vấn chỉ trả về 1 kết quả duy nhất ngay cả khi có nhiều SV cùng GPA cao nhất' },
      { label: 'D', text: 'Cần sử dụng JOIN thay vì subquery để tối ưu hiệu năng' },
    ],
  },
  {
    id: 2,
    content: 'Chuẩn hóa dạng 3NF (Third Normal Form) yêu cầu điều kiện nào ngoài việc đã đạt 2NF?',
    options: [
      { label: 'A', text: 'Không có thuộc tính đa trị' },
      { label: 'B', text: 'Không có phụ thuộc hàm bắc cầu (transitive dependency)' },
      { label: 'C', text: 'Mỗi bảng chỉ có 1 khóa chính' },
      { label: 'D', text: 'Không có thuộc tính phụ thuộc một phần vào khóa chính' },
    ],
  },
  {
    id: 3,
    content: 'Câu lệnh SQL nào dùng để tạo INDEX trên cột `email` của bảng `users`?',
    code: `-- Chọn đáp án đúng:`,
    options: [
      { label: 'A', text: 'CREATE INDEX idx_email ON users(email);' },
      { label: 'B', text: 'ALTER TABLE users ADD INDEX email;' },
      { label: 'C', text: 'INSERT INDEX idx_email INTO users(email);' },
      { label: 'D', text: 'SET INDEX users.email = idx_email;' },
    ],
  },
  {
    id: 4,
    content: 'Trong ACID, tính chất "Isolation" đảm bảo điều gì?',
    options: [
      { label: 'A', text: 'Mỗi giao dịch hoặc hoàn thành toàn bộ hoặc không thay đổi gì' },
      { label: 'B', text: 'Dữ liệu luôn ở trạng thái hợp lệ sau mỗi giao dịch' },
      { label: 'C', text: 'Các giao dịch đồng thời không ảnh hưởng lẫn nhau' },
      { label: 'D', text: 'Dữ liệu đã commit sẽ không bị mất ngay cả khi hệ thống lỗi' },
    ],
  },
  {
    id: 5,
    content: 'Loại JOIN nào trả về tất cả các hàng từ bảng bên trái và các hàng khớp từ bảng bên phải?',
    options: [
      { label: 'A', text: 'INNER JOIN' },
      { label: 'B', text: 'LEFT JOIN' },
      { label: 'C', text: 'RIGHT JOIN' },
      { label: 'D', text: 'CROSS JOIN' },
    ],
  },
  {
    id: 6,
    content: 'Deadlock trong cơ sở dữ liệu xảy ra khi nào?',
    options: [
      { label: 'A', text: 'Khi một giao dịch chạy quá lâu' },
      { label: 'B', text: 'Khi hai hay nhiều giao dịch chờ đợi lẫn nhau để giải phóng tài nguyên' },
      { label: 'C', text: 'Khi bảng không có PRIMARY KEY' },
      { label: 'D', text: 'Khi có quá nhiều INDEX trên cùng một bảng' },
    ],
  },
];

// ────────────────────────────────────────────────────────────
// 3. Thuật toán
// ────────────────────────────────────────────────────────────
const algorithmQuestions: Question[] = [
  {
    id: 1,
    content: 'Đoạn mã dưới đây cài đặt thuật toán tìm kiếm nào? Và độ phức tạp thời gian trung bình của nó là bao nhiêu?',
    code: `function search(arr, target) {\n  let left = 0, right = arr.length - 1;\n  while (left <= right) {\n    const mid = Math.floor((left + right) / 2);\n    if (arr[mid] === target) return mid;\n    if (arr[mid] < target) left = mid + 1;\n    else right = mid - 1;\n  }\n  return -1;\n}`,
    options: [
      { label: 'A', text: 'Linear Search — O(n)' },
      { label: 'B', text: 'Binary Search — O(log n)' },
      { label: 'C', text: 'Interpolation Search — O(log log n)' },
      { label: 'D', text: 'Jump Search — O(√n)' },
    ],
  },
  {
    id: 2,
    content: 'Thuật toán sắp xếp nào sau đây có độ phức tạp thời gian trung bình và xấu nhất đều là O(n log n), đồng thời ổn định (stable)?',
    options: [
      { label: 'A', text: 'Quick Sort' },
      { label: 'B', text: 'Heap Sort' },
      { label: 'C', text: 'Merge Sort' },
      { label: 'D', text: 'Selection Sort' },
    ],
  },
  {
    id: 3,
    content: 'Cho đoạn mã đệ quy sau, độ phức tạp thời gian của hàm là bao nhiêu?',
    code: `function fib(n) {\n  if (n <= 1) return n;\n  return fib(n - 1) + fib(n - 2);\n}`,
    options: [
      { label: 'A', text: 'O(n)' },
      { label: 'B', text: 'O(n log n)' },
      { label: 'C', text: 'O(2^n)' },
      { label: 'D', text: 'O(n^2)' },
    ],
  },
  {
    id: 4,
    content: 'Cấu trúc dữ liệu nào phù hợp nhất để cài đặt hàng đợi ưu tiên (Priority Queue)?',
    options: [
      { label: 'A', text: 'Array đã sắp xếp' },
      { label: 'B', text: 'Linked List' },
      { label: 'C', text: 'Binary Heap' },
      { label: 'D', text: 'Stack' },
    ],
  },
  {
    id: 5,
    content: 'Thuật toán Dijkstra dùng để giải quyết bài toán nào?',
    options: [
      { label: 'A', text: 'Tìm cây khung nhỏ nhất (MST)' },
      { label: 'B', text: 'Tìm đường đi ngắn nhất từ một đỉnh nguồn đến các đỉnh còn lại' },
      { label: 'C', text: 'Sắp xếp topo trên đồ thị có hướng' },
      { label: 'D', text: 'Kiểm tra tính liên thông của đồ thị' },
    ],
  },
  {
    id: 6,
    content: 'Trong bảng băm (Hash Table), kỹ thuật nào được sử dụng để xử lý đụng độ (collision)?',
    options: [
      { label: 'A', text: 'Binary Search' },
      { label: 'B', text: 'Separate Chaining và Open Addressing' },
      { label: 'C', text: 'Depth-First Search' },
      { label: 'D', text: 'Divide and Conquer' },
    ],
  },
];

// ────────────────────────────────────────────────────────────
// 4. Lập trình OOP
// ────────────────────────────────────────────────────────────
const oopQuestions: Question[] = [
  {
    id: 1,
    content: 'Trong lập trình hướng đối tượng, nguyên lý nào cho phép một lớp con cung cấp cài đặt riêng cho phương thức đã được định nghĩa ở lớp cha?',
    options: [
      { label: 'A', text: 'Encapsulation (Đóng gói)' },
      { label: 'B', text: 'Abstraction (Trừu tượng hóa)' },
      { label: 'C', text: 'Polymorphism (Đa hình)' },
      { label: 'D', text: 'Inheritance (Kế thừa)' },
    ],
  },
  {
    id: 2,
    content: 'Đoạn code Java sau minh họa nguyên lý OOP nào?',
    code: `public class Animal {\n  private String name;\n  \n  public String getName() {\n    return this.name;\n  }\n  \n  public void setName(String name) {\n    this.name = name;\n  }\n}`,
    options: [
      { label: 'A', text: 'Inheritance — vì lớp có thể được kế thừa' },
      { label: 'B', text: 'Encapsulation — vì thuộc tính private được truy cập qua getter/setter' },
      { label: 'C', text: 'Polymorphism — vì phương thức có thể bị ghi đè' },
      { label: 'D', text: 'Abstraction — vì lớp ẩn đi chi tiết cài đặt' },
    ],
  },
  {
    id: 3,
    content: 'Sự khác biệt chính giữa Abstract Class và Interface trong Java là gì?',
    options: [
      { label: 'A', text: 'Abstract Class có thể có constructor và thuộc tính, Interface thì không (trước Java 8)' },
      { label: 'B', text: 'Interface có thể kế thừa nhiều class, Abstract Class thì không' },
      { label: 'C', text: 'Abstract Class nhanh hơn Interface khi runtime' },
      { label: 'D', text: 'Không có sự khác biệt, chúng hoàn toàn giống nhau' },
    ],
  },
  {
    id: 4,
    content: 'Nguyên lý SOLID nào phát biểu rằng "Một class chỉ nên có một lý do để thay đổi"?',
    options: [
      { label: 'A', text: 'Open/Closed Principle' },
      { label: 'B', text: 'Single Responsibility Principle' },
      { label: 'C', text: 'Liskov Substitution Principle' },
      { label: 'D', text: 'Dependency Inversion Principle' },
    ],
  },
  {
    id: 5,
    content: 'Design Pattern nào đảm bảo một class chỉ có duy nhất một instance trong toàn bộ ứng dụng?',
    options: [
      { label: 'A', text: 'Factory Pattern' },
      { label: 'B', text: 'Observer Pattern' },
      { label: 'C', text: 'Singleton Pattern' },
      { label: 'D', text: 'Strategy Pattern' },
    ],
  },
  {
    id: 6,
    content: 'Từ khóa `super` trong Java được sử dụng để làm gì?',
    options: [
      { label: 'A', text: 'Tạo một đối tượng mới của class hiện tại' },
      { label: 'B', text: 'Gọi constructor hoặc phương thức của lớp cha' },
      { label: 'C', text: 'Khai báo một phương thức trừu tượng' },
      { label: 'D', text: 'Ngăn không cho class bị kế thừa' },
    ],
  },
];

// ────────────────────────────────────────────────────────────
// 5. Hệ điều hành
// ────────────────────────────────────────────────────────────
const osQuestions: Question[] = [
  {
    id: 1,
    content: 'Thuật toán lập lịch CPU nào sau đây có thể gây ra hiện tượng "starvation" (chết đói) cho các tiến trình có độ ưu tiên thấp?',
    code: `// Ví dụ minh họa Priority Scheduling\nProcess  Burst  Priority\nP1       10     3\nP2       1      1  (highest)\nP3       2      4\nP4       1      5\nP5       5      2`,
    options: [
      { label: 'A', text: 'Round Robin (RR)' },
      { label: 'B', text: 'First Come First Served (FCFS)' },
      { label: 'C', text: 'Priority Scheduling (Lập lịch theo độ ưu tiên)' },
      { label: 'D', text: 'Shortest Job First — Non-preemptive (SJF)' },
    ],
  },
  {
    id: 2,
    content: 'Trong quản lý bộ nhớ, thuật toán thay thế trang nào loại bỏ trang ít được sử dụng gần đây nhất?',
    options: [
      { label: 'A', text: 'FIFO (First In, First Out)' },
      { label: 'B', text: 'LRU (Least Recently Used)' },
      { label: 'C', text: 'Optimal Page Replacement' },
      { label: 'D', text: 'LFU (Least Frequently Used)' },
    ],
  },
  {
    id: 3,
    content: 'Semaphore trong hệ điều hành được sử dụng để giải quyết vấn đề gì?',
    options: [
      { label: 'A', text: 'Lập lịch CPU' },
      { label: 'B', text: 'Quản lý bộ nhớ ảo' },
      { label: 'C', text: 'Đồng bộ hóa tiến trình và tránh race condition' },
      { label: 'D', text: 'Quản lý hệ thống file' },
    ],
  },
  {
    id: 4,
    content: 'Thrashing xảy ra khi nào trong hệ thống sử dụng bộ nhớ ảo?',
    options: [
      { label: 'A', text: 'Khi CPU quá nóng và cần giảm tốc' },
      { label: 'B', text: 'Khi hệ thống dành phần lớn thời gian để swap trang vào/ra thay vì thực thi' },
      { label: 'C', text: 'Khi ổ cứng bị đầy' },
      { label: 'D', text: 'Khi có quá nhiều tiến trình zombie' },
    ],
  },
  {
    id: 5,
    content: 'Sự khác biệt chính giữa Process và Thread là gì?',
    options: [
      { label: 'A', text: 'Process nhanh hơn Thread' },
      { label: 'B', text: 'Thread chia sẻ không gian địa chỉ với process cha, còn process có không gian riêng' },
      { label: 'C', text: 'Thread không thể giao tiếp với nhau' },
      { label: 'D', text: 'Process luôn chạy tuần tự, Thread chạy song song' },
    ],
  },
  {
    id: 6,
    content: '4 điều kiện cần để Deadlock xảy ra KHÔNG bao gồm điều kiện nào?',
    options: [
      { label: 'A', text: 'Mutual Exclusion' },
      { label: 'B', text: 'Hold and Wait' },
      { label: 'C', text: 'Preemption' },
      { label: 'D', text: 'Circular Wait' },
    ],
  },
];

// ============================================================
// Subject Registry
// ============================================================
export const SUBJECTS: Subject[] = [
  {
    id: 'mang-may-tinh',
    name: 'Mạng máy tính',
    description: 'Mô hình OSI/TCP-IP, giao thức mạng, định tuyến, subnetting và bảo mật mạng.',
    icon: '🌐',
    color: 'info',
    questionCount: 6,
    duration: 15,
    difficulty: 'Trung bình',
    questions: networkQuestions,
  },
  {
    id: 'co-so-du-lieu',
    name: 'Cơ sở dữ liệu',
    description: 'SQL, chuẩn hóa, ACID, JOIN, indexing, deadlock và tối ưu truy vấn.',
    icon: '🗄️',
    color: 'success',
    questionCount: 6,
    duration: 15,
    difficulty: 'Trung bình',
    questions: databaseQuestions,
  },
  {
    id: 'thuat-toan',
    name: 'Cấu trúc dữ liệu & Giải thuật',
    description: 'Tìm kiếm, sắp xếp, đệ quy, cấu trúc dữ liệu, đồ thị và bảng băm.',
    icon: '🧮',
    color: 'danger',
    questionCount: 6,
    duration: 15,
    difficulty: 'Nâng cao',
    questions: algorithmQuestions,
  },
  {
    id: 'lap-trinh-oop',
    name: 'Lập trình hướng đối tượng',
    description: 'Đóng gói, kế thừa, đa hình, trừu tượng, SOLID và Design Patterns.',
    icon: '🏗️',
    color: 'warning',
    questionCount: 6,
    duration: 15,
    difficulty: 'Trung bình',
    questions: oopQuestions,
  },
  {
    id: 'he-dieu-hanh',
    name: 'Hệ điều hành',
    description: 'Lập lịch CPU, quản lý bộ nhớ, đồng bộ tiến trình, deadlock và hệ thống file.',
    icon: '💻',
    color: 'secondary',
    questionCount: 6,
    duration: 15,
    difficulty: 'Nâng cao',
    questions: osQuestions,
  },
];

export function getSubjectById(id: string): Subject | undefined {
  return SUBJECTS.find((s) => s.id === id);
}
