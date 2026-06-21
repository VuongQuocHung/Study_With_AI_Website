"""Tên hiển thị tiếng Việt cho từng topic_id trong bkt_topics.json.

Tách riêng khỏi bkt_topics.json vì đây là mối quan tâm của tầng nội dung
(dùng làm query cho RAGEngine.create_study_package khi sinh content/quiz/
flashcard cho một topic cụ thể), không phải tham số BKT. Khớp 1:1 với
TOPIC_META ở frontend/src/data/bktTopics.ts — sửa ở đâu thì nhớ sửa cả hai.
"""

from typing import Dict

TOPIC_LABELS: Dict[str, str] = {
    # Cấu trúc dữ liệu và Giải thuật (ctdl_gt)
    "array_1d": "Mảng một chiều",
    "linked_list": "Danh sách liên kết",
    "stack": "Ngăn xếp (Stack)",
    "queue": "Hàng đợi (Queue)",
    "binary_tree": "Cây nhị phân",
    "bst": "Cây tìm kiếm nhị phân (BST)",
    "avl_tree": "Cây AVL",
    "heap": "Heap",
    "hash_table": "Bảng băm (Hash Table)",
    "graph": "Đồ thị (Graph)",
    "sorting": "Sắp xếp (Sorting)",
    "searching": "Tìm kiếm (Searching)",
    "recursion": "Đệ quy",
    "dynamic_programming": "Quy hoạch động (DP)",
    "greedy": "Thuật toán tham lam (Greedy)",
    "divide_and_conquer": "Chia để trị",
    "complexity_analysis": "Phân tích độ phức tạp",

    # Cơ sở dữ liệu (csdl)
    "sql_basic": "SQL cơ bản",
    "sql_join": "SQL JOIN",
    "sql_subquery": "Subquery",
    "sql_aggregation": "Hàm tổng hợp & GROUP BY",
    "normalization": "Chuẩn hóa dữ liệu",
    "er_diagram": "Mô hình ER",
    "indexing_db": "Index & Tối ưu truy vấn",
    "transaction": "Transaction & ACID",

    # Mạng máy tính (mang)
    "osi_model": "Mô hình OSI",
    "tcp_ip": "TCP/IP",
    "dns": "DNS",
    "http": "HTTP/HTTPS",
    "subnetting": "Subnetting",
    "routing": "Định tuyến (Routing)",
    "network_security": "Bảo mật mạng",
    "socket_programming": "Lập trình Socket",

    # Hệ điều hành (hdh)
    "process_management": "Quản lý tiến trình",
    "thread": "Luồng (Thread)",
    "cpu_scheduling": "Lập lịch CPU",
    "deadlock": "Deadlock",
    "memory_management": "Quản lý bộ nhớ",
    "virtual_memory": "Bộ nhớ ảo",
    "file_system": "Hệ thống file",
    "synchronization": "Đồng bộ hóa",

    # Lập trình hướng đối tượng (oop)
    "encapsulation": "Đóng gói (Encapsulation)",
    "inheritance": "Kế thừa (Inheritance)",
    "polymorphism": "Đa hình (Polymorphism)",
    "abstraction": "Trừu tượng hóa (Abstraction)",
    "interface": "Interface",
    "solid_principles": "SOLID Principles",
    "design_patterns": "Design Patterns",
    "object_lifecycle": "Constructor & Lifecycle đối tượng",
}


def get_topic_label(topic_id: str) -> str:
    """Trả về tên hiển thị của topic, hoặc chính topic_id nếu chưa khai báo."""
    return TOPIC_LABELS.get(topic_id, topic_id)
