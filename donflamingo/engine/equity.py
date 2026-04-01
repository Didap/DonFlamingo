"""Monte Carlo equity calculator using eval7."""

import random

import eval7

from donflamingo.capture.models import Card
from donflamingo.config import MONTE_CARLO_ITERATIONS


def _to_eval7(card: Card) -> eval7.Card:
    return eval7.Card(card.to_eval7())


def calculate_equity(
    hero_cards: tuple[Card, Card],
    board: list[Card],
    num_opponents: int = 1,
    iterations: int = MONTE_CARLO_ITERATIONS,
) -> float:
    """Calculate hero's equity vs N random opponent hands using Monte Carlo.

    Returns win probability (0.0 to 1.0).
    """
    hero = [_to_eval7(c) for c in hero_cards]
    board_cards = [_to_eval7(c) for c in board]

    # Build remaining deck (remove known cards)
    all_cards = eval7.Deck().cards
    known = set(str(c) for c in hero + board_cards)
    remaining = [c for c in all_cards if str(c) not in known]

    wins = 0
    ties = 0

    for _ in range(iterations):
        random.shuffle(remaining)
        idx = 0

        # Deal opponent hands
        opp_hands = []
        for _ in range(num_opponents):
            opp_hands.append([remaining[idx], remaining[idx + 1]])
            idx += 2

        # Complete board to 5 cards
        sim_board = list(board_cards)
        cards_needed = 5 - len(sim_board)
        for _ in range(cards_needed):
            sim_board.append(remaining[idx])
            idx += 1

        # Evaluate all hands
        hero_score = eval7.evaluate(hero + sim_board)
        best_opp = max(eval7.evaluate(opp + sim_board) for opp in opp_hands)

        if hero_score > best_opp:
            wins += 1
        elif hero_score == best_opp:
            ties += 1

    return (wins + ties * 0.5) / iterations


def calculate_equity_quick(
    hero_cards: tuple[Card, Card],
    board: list[Card],
    num_opponents: int = 1,
) -> float:
    """Quick equity estimate using rule of 2 and 4 for draws.

    Fallback when Monte Carlo is too slow (shouldn't happen on M4).
    Uses 2000 iterations for a fast approximation.
    """
    return calculate_equity(hero_cards, board, num_opponents, iterations=2000)
