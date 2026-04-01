"""Postflop hand analysis: hand strength, draws, outs."""

from donflamingo.capture.models import Card, Suit, VALID_RANKS


RANK_VALUES = {r: i for i, r in enumerate("23456789TJQKA")}


def count_outs(
    hero_cards: tuple[Card, Card],
    board: list[Card],
) -> tuple[int, list[str]]:
    """Count the number of outs to improve the hand.

    Returns (num_outs, list of draw descriptions).
    """
    if len(board) < 3:
        return 0, []

    all_cards = list(hero_cards) + board
    outs = 0
    draws = []

    # Flush draw
    flush_outs = _flush_draw_outs(hero_cards, board)
    if flush_outs > 0:
        outs += flush_outs
        draws.append(f"Flush draw ({flush_outs} outs)")

    # Straight draw
    straight_outs, straight_type = _straight_draw_outs(hero_cards, board)
    if straight_outs > 0:
        outs += straight_outs
        draws.append(f"{straight_type} ({straight_outs} outs)")

    # Overcards
    overcard_outs = _overcard_outs(hero_cards, board)
    if overcard_outs > 0 and not draws:  # only count if no other draw
        outs += overcard_outs
        draws.append(f"Overcards ({overcard_outs} outs)")

    return outs, draws


def _flush_draw_outs(hero_cards: tuple[Card, Card], board: list[Card]) -> int:
    """Count flush draw outs."""
    for suit in Suit:
        suited_count = sum(
            1 for c in list(hero_cards) + board if c.suit == suit
        )
        hero_suited = sum(1 for c in hero_cards if c.suit == suit)
        if suited_count == 4 and hero_suited >= 1:
            return 9  # 13 - 4 = 9 remaining suited cards
    return 0


def _straight_draw_outs(
    hero_cards: tuple[Card, Card], board: list[Card]
) -> tuple[int, str]:
    """Count straight draw outs. Returns (outs, type)."""
    all_ranks = sorted(set(RANK_VALUES[c.rank] for c in list(hero_cards) + board))

    # Check for OESD (open-ended straight draw): 4 consecutive ranks
    for i in range(len(all_ranks) - 3):
        window = all_ranks[i : i + 4]
        if window[-1] - window[0] == 3 and len(window) == 4:
            # Check it uses at least one hero card
            hero_ranks = {RANK_VALUES[c.rank] for c in hero_cards}
            if hero_ranks & set(window):
                return 8, "Open-ended straight draw"

    # Check for gutshot (inside straight draw): 4 out of 5 consecutive
    for i in range(len(all_ranks) - 2):
        for gap in range(1, 5):
            window = [r for r in all_ranks if all_ranks[i] <= r <= all_ranks[i] + 4]
            if len(window) == 4 and (all_ranks[i] + 4 - all_ranks[i]) == 4:
                hero_ranks = {RANK_VALUES[c.rank] for c in hero_cards}
                if hero_ranks & set(window):
                    return 4, "Gutshot straight draw"
                break

    return 0, ""


def _overcard_outs(hero_cards: tuple[Card, Card], board: list[Card]) -> int:
    """Count overcard outs (cards higher than board)."""
    if not board:
        return 0
    board_max = max(RANK_VALUES[c.rank] for c in board)
    overcards = [c for c in hero_cards if RANK_VALUES[c.rank] > board_max]
    return len(overcards) * 3  # each overcard has ~3 outs to make top pair


def quick_equity_from_outs(outs: int, cards_to_come: int) -> float:
    """Rule of 2 and 4 quick equity estimate.

    Flop (2 cards to come): outs * 4
    Turn (1 card to come): outs * 2
    """
    if cards_to_come == 2:
        return min(outs * 4, 100) / 100
    return min(outs * 2, 100) / 100


def categorize_hand(
    hero_cards: tuple[Card, Card],
    board: list[Card],
    hand_class: str,
) -> str:
    """Categorize hand strength for decision-making."""
    hc = hand_class.lower()
    if "royal flush" in hc or "straight flush" in hc:
        return "monster"
    if "four of a kind" in hc or "full house" in hc:
        return "monster"
    if "flush" in hc or "straight" in hc:
        return "strong"
    if "three of a kind" in hc:
        return "strong"
    if "two pair" in hc:
        return "medium"
    if "pair" in hc:
        # Check if it's top pair, middle pair, or bottom pair
        board_ranks = sorted([RANK_VALUES[c.rank] for c in board], reverse=True)
        hero_ranks = [RANK_VALUES[c.rank] for c in hero_cards]
        paired_rank = max(
            (r for r in hero_ranks if r in [RANK_VALUES[c.rank] for c in board]),
            default=max(hero_ranks),
        )
        if board_ranks and paired_rank >= board_ranks[0]:
            return "medium"  # top pair
        return "weak"  # middle/bottom pair
    return "weak"  # high card
