"""Tests for FSRS module."""

from datetime import datetime
from src.modules.fsrs.scheduler import FSRSScheduler
from src.modules.fsrs.models import Card, CardState


def test_new_card_first_review():
    """First review of a new card should set learning state."""
    scheduler = FSRSScheduler()
    card = Card(card_id="test-1")

    card, log = scheduler.review(card, rating=3)
    assert card.state == CardState.LEARNING
    assert card.stability > 0
    assert card.next_review is not None


def test_again_rating_causes_relearning():
    """Rating=1 (Again) should trigger relearning state."""
    scheduler = FSRSScheduler()
    card = Card(card_id="test-2")

    # First review
    card, _ = scheduler.review(card, rating=3)
    # Second review — forgot
    card, _ = scheduler.review(card, rating=1, review_date=card.next_review)

    assert card.state == CardState.RELEARNING
    assert card.lapses == 1


def test_easy_rating_longer_interval():
    """Easy rating should produce longer interval than Good."""
    scheduler = FSRSScheduler()

    card_good = Card(card_id="good")
    card_easy = Card(card_id="easy")

    card_good, _ = scheduler.review(card_good, rating=3)
    card_easy, _ = scheduler.review(card_easy, rating=4)

    assert card_easy.scheduled_days >= card_good.scheduled_days


def test_retrievability_decreases_over_time():
    """Retrievability should decrease as time passes."""
    scheduler = FSRSScheduler()
    r1 = scheduler._retrievability(stability=10.0, elapsed_days=1)
    r2 = scheduler._retrievability(stability=10.0, elapsed_days=30)
    assert r1 > r2
