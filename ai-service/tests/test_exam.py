"""Tests for Exam module."""

from src.modules.exam.generator import _parse_questions


def test_parse_questions_valid_json():
    """Test parsing valid JSON questions from LLM output."""
    raw = """Here are the questions:
[
  {
    "question": "SQL JOIN nào trả về tất cả hàng?",
    "options": ["A. INNER JOIN", "B. LEFT JOIN", "C. CROSS JOIN", "D. SELF JOIN"],
    "correct_answer": "C",
    "explanation": "CROSS JOIN trả về tích Descartes.",
    "bloom_level": "remember"
  }
]"""
    questions = _parse_questions(raw, "SQL JOIN")
    assert len(questions) == 1
    assert questions[0].correct_answer == "C"
    assert questions[0].topic == "SQL JOIN"


def test_parse_questions_invalid_json():
    """Malformed JSON should return empty list."""
    questions = _parse_questions("no json here", "test")
    assert questions == []
