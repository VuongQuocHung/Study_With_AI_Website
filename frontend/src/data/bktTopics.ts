// ============================================================
// Topic metadata — khớp với ai-service/src/modules/bkt/bkt_topics.json
// Dùng để hiển thị tên tiếng Việt + độ khó cho từng topic_id mà BKT trả về.
// ============================================================

// Subject id của frontend (quizData.ts) → subject key của backend (bkt_topics.json).
export const FRONTEND_TO_BACKEND_SUBJECT: Record<string, string> = {
  'mang-may-tinh': 'mang',
  'co-so-du-lieu': 'csdl',
  'thuat-toan': 'ctdl_gt',
  'he-dieu-hanh': 'hdh',
  'lap-trinh-oop': 'oop',
};

export const BACKEND_SUBJECT_NAMES: Record<string, string> = {
  'mang': 'Mạng máy tính',
  'csdl': 'Cơ sở dữ liệu',
  'ctdl_gt': 'Cấu trúc dữ liệu & Thuật toán',
  'hdh': 'Hệ điều hành',
  'oop': 'Lập trình OOP',
};

export interface TopicMeta {
  name: string;
  difficulty: 'Cơ bản' | 'Trung bình' | 'Nâng cao';
}

export const TOPIC_META: Record<string, TopicMeta> = {
  // Cấu trúc dữ liệu và Giải thuật (ctdl_gt)
  array_1d: { name: 'Mảng một chiều', difficulty: 'Cơ bản' },
  linked_list: { name: 'Danh sách liên kết', difficulty: 'Trung bình' },
  stack: { name: 'Ngăn xếp (Stack)', difficulty: 'Cơ bản' },
  queue: { name: 'Hàng đợi (Queue)', difficulty: 'Cơ bản' },
  binary_tree: { name: 'Cây nhị phân', difficulty: 'Nâng cao' },
  bst: { name: 'Cây tìm kiếm nhị phân (BST)', difficulty: 'Nâng cao' },
  avl_tree: { name: 'Cây AVL', difficulty: 'Nâng cao' },
  heap: { name: 'Heap', difficulty: 'Nâng cao' },
  hash_table: { name: 'Bảng băm (Hash Table)', difficulty: 'Trung bình' },
  graph: { name: 'Đồ thị (Graph)', difficulty: 'Nâng cao' },
  sorting: { name: 'Sắp xếp (Sorting)', difficulty: 'Trung bình' },
  searching: { name: 'Tìm kiếm (Searching)', difficulty: 'Cơ bản' },
  recursion: { name: 'Đệ quy', difficulty: 'Nâng cao' },
  dynamic_programming: { name: 'Quy hoạch động (DP)', difficulty: 'Nâng cao' },
  greedy: { name: 'Thuật toán tham lam (Greedy)', difficulty: 'Nâng cao' },
  divide_and_conquer: { name: 'Chia để trị', difficulty: 'Nâng cao' },
  complexity_analysis: { name: 'Phân tích độ phức tạp', difficulty: 'Trung bình' },

  // Cơ sở dữ liệu (csdl)
  sql_basic: { name: 'SQL cơ bản', difficulty: 'Cơ bản' },
  sql_join: { name: 'SQL JOIN', difficulty: 'Nâng cao' },
  sql_subquery: { name: 'Subquery', difficulty: 'Nâng cao' },
  sql_aggregation: { name: 'Hàm tổng hợp & GROUP BY', difficulty: 'Trung bình' },
  normalization: { name: 'Chuẩn hóa dữ liệu', difficulty: 'Nâng cao' },
  er_diagram: { name: 'Mô hình ER', difficulty: 'Trung bình' },
  indexing_db: { name: 'Index & Tối ưu truy vấn', difficulty: 'Nâng cao' },
  transaction: { name: 'Transaction & ACID', difficulty: 'Nâng cao' },

  // Mạng máy tính (mang)
  osi_model: { name: 'Mô hình OSI', difficulty: 'Trung bình' },
  tcp_ip: { name: 'TCP/IP', difficulty: 'Nâng cao' },
  dns: { name: 'DNS', difficulty: 'Cơ bản' },
  http: { name: 'HTTP/HTTPS', difficulty: 'Cơ bản' },
  subnetting: { name: 'Subnetting', difficulty: 'Nâng cao' },
  routing: { name: 'Định tuyến (Routing)', difficulty: 'Nâng cao' },
  network_security: { name: 'Bảo mật mạng', difficulty: 'Nâng cao' },
  socket_programming: { name: 'Lập trình Socket', difficulty: 'Nâng cao' },

  // Hệ điều hành (hdh)
  process_management: { name: 'Quản lý tiến trình', difficulty: 'Trung bình' },
  thread: { name: 'Luồng (Thread)', difficulty: 'Nâng cao' },
  cpu_scheduling: { name: 'Lập lịch CPU', difficulty: 'Nâng cao' },
  deadlock: { name: 'Deadlock', difficulty: 'Nâng cao' },
  memory_management: { name: 'Quản lý bộ nhớ', difficulty: 'Nâng cao' },
  virtual_memory: { name: 'Bộ nhớ ảo', difficulty: 'Nâng cao' },
  file_system: { name: 'Hệ thống file', difficulty: 'Trung bình' },
  synchronization: { name: 'Đồng bộ hóa', difficulty: 'Nâng cao' },

  // Lập trình hướng đối tượng (oop)
  encapsulation: { name: 'Đóng gói (Encapsulation)', difficulty: 'Cơ bản' },
  inheritance: { name: 'Kế thừa (Inheritance)', difficulty: 'Trung bình' },
  polymorphism: { name: 'Đa hình (Polymorphism)', difficulty: 'Nâng cao' },
  abstraction: { name: 'Trừu tượng hóa (Abstraction)', difficulty: 'Trung bình' },
  interface: { name: 'Interface', difficulty: 'Trung bình' },
  solid_principles: { name: 'SOLID Principles', difficulty: 'Nâng cao' },
  design_patterns: { name: 'Design Patterns', difficulty: 'Nâng cao' },
  object_lifecycle: { name: 'Constructor & Lifecycle đối tượng', difficulty: 'Trung bình' },
};
