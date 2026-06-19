"""Registry Card FSRS dùng chung giữa các router (fsrs, bkt_bridge...).

Tách riêng theo từng student_id — tránh trường hợp hai sinh viên cùng có
một card_id giống nhau (ví dụ card_id chính là skill_id như "bst", "sql_join")
bị ghi đè lẫn nhau nếu dùng một dict toàn cục chung không phân biệt sinh viên.
"""

from src.modules.fsrs.models import Card

# In-memory card store (replace with DB in production)
# student_id -> {card_id: Card}
_cards: dict[str, dict[str, Card]] = {}


def get_cards(student_id: str) -> dict[str, Card]:
    return _cards.setdefault(student_id, {})


def get_card(student_id: str, card_id: str) -> Card:
    cards = get_cards(student_id)
    if card_id not in cards:
        cards[card_id] = Card(card_id=card_id)
    return cards[card_id]
