"""Hand evaluation using treys library."""

from treys import Card as TreysCard, Evaluator as TreysEvaluator

from donflamingo.capture.models import Card


_evaluator = TreysEvaluator()

# treys rank classes
RANK_CLASS_NAMES = {
    1: "Royal Flush",
    2: "Straight Flush",
    3: "Four of a Kind",
    4: "Full House",
    5: "Flush",
    6: "Straight",
    7: "Three of a Kind",
    8: "Two Pair",
    9: "Pair",
    10: "High Card",
}

# Total distinct hand rankings in treys
MAX_RANK = 7462


def _to_treys(card: Card) -> int:
    """Convert our Card to treys integer representation."""
    return TreysCard.new(card.to_treys())


def evaluate(hole_cards: tuple[Card, Card], board: list[Card]) -> int:
    """Evaluate a hand. Returns rank (1 = best, 7462 = worst)."""
    tc = [_to_treys(c) for c in hole_cards]
    bc = [_to_treys(c) for c in board]
    return _evaluator.evaluate(bc, tc)


def hand_class(hole_cards: tuple[Card, Card], board: list[Card]) -> str:
    """Get human-readable hand class name."""
    rank = evaluate(hole_cards, board)
    rc = _evaluator.get_rank_class(rank)
    return _evaluator.class_to_string(rc)


def hand_percentile(hole_cards: tuple[Card, Card], board: list[Card]) -> float:
    """Get hand percentile (0.0 = worst, 1.0 = best/nuts)."""
    rank = evaluate(hole_cards, board)
    return 1.0 - (rank / MAX_RANK)
