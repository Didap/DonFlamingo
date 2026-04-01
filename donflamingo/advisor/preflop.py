"""Preflop hand ranges and recommendations for 6-max NL Hold'em."""

from donflamingo.capture.models import Card


def _hand_key(c1: Card, c2: Card) -> str:
    """Convert two cards to a canonical hand key like 'AKs', 'QJo', '99'."""
    ranks = "AKQJT98765432"
    r1, r2 = c1.rank, c2.rank
    # Sort by rank strength
    if ranks.index(r1) > ranks.index(r2):
        r1, r2 = r2, r1
    suited = "s" if c1.suit == c2.suit else "o"
    if r1 == r2:
        return r1 + r2  # pair, no suit suffix
    return r1 + r2 + suited


# 6-max opening ranges by position
# Based on standard TAG/GTO-influenced ranges for micro-stakes
OPEN_RAISE = {
    "UTG": {
        "AA", "KK", "QQ", "JJ", "TT", "99", "88", "77",
        "AKs", "AQs", "AJs", "ATs", "A9s", "A5s", "A4s",
        "KQs", "KJs", "KTs", "QJs", "QTs", "JTs", "T9s",
        "AKo", "AQo", "AJo",
    },
    "MP": {
        "AA", "KK", "QQ", "JJ", "TT", "99", "88", "77", "66",
        "AKs", "AQs", "AJs", "ATs", "A9s", "A8s", "A5s", "A4s", "A3s",
        "KQs", "KJs", "KTs", "K9s", "QJs", "QTs", "JTs", "T9s", "98s",
        "AKo", "AQo", "AJo", "ATo", "KQo",
    },
    "CO": {
        "AA", "KK", "QQ", "JJ", "TT", "99", "88", "77", "66", "55",
        "AKs", "AQs", "AJs", "ATs", "A9s", "A8s", "A7s", "A6s", "A5s", "A4s", "A3s", "A2s",
        "KQs", "KJs", "KTs", "K9s", "K8s", "QJs", "QTs", "Q9s", "JTs", "J9s", "T9s", "98s", "87s", "76s",
        "AKo", "AQo", "AJo", "ATo", "A9o", "KQo", "KJo", "QJo",
    },
    "BTN": {
        "AA", "KK", "QQ", "JJ", "TT", "99", "88", "77", "66", "55", "44", "33", "22",
        "AKs", "AQs", "AJs", "ATs", "A9s", "A8s", "A7s", "A6s", "A5s", "A4s", "A3s", "A2s",
        "KQs", "KJs", "KTs", "K9s", "K8s", "K7s", "K6s", "K5s",
        "QJs", "QTs", "Q9s", "Q8s", "JTs", "J9s", "J8s", "T9s", "T8s", "98s", "97s", "87s", "86s", "76s", "75s", "65s", "64s", "54s",
        "AKo", "AQo", "AJo", "ATo", "A9o", "A8o", "KQo", "KJo", "KTo", "QJo", "QTo", "JTo",
    },
    "SB": {
        "AA", "KK", "QQ", "JJ", "TT", "99", "88", "77", "66", "55",
        "AKs", "AQs", "AJs", "ATs", "A9s", "A8s", "A7s", "A5s", "A4s", "A3s", "A2s",
        "KQs", "KJs", "KTs", "K9s", "QJs", "QTs", "Q9s", "JTs", "J9s", "T9s", "98s", "87s", "76s",
        "AKo", "AQo", "AJo", "ATo", "KQo", "KJo",
    },
    "BB": set(),  # BB doesn't open-raise (already has money in)
}

# 3-bet range (vs open raise)
THREE_BET = {
    "value": {"AA", "KK", "QQ", "AKs", "AKo"},
    "bluff": {"A5s", "A4s", "76s", "65s", "54s"},  # suited connectors as bluffs
}


def get_preflop_action(
    hero_cards: tuple[Card, Card],
    hero_position: str,
    facing_raise: bool = False,
    num_raises: int = 0,
) -> tuple[str, str]:
    """Get preflop recommendation.

    Returns (action, reason) where action is "RAISE", "CALL", "FOLD", "3-BET".
    """
    hand = _hand_key(hero_cards[0], hero_cards[1])
    pos = hero_position.upper()

    if not facing_raise:
        # No one has raised yet — should we open?
        open_range = OPEN_RAISE.get(pos, OPEN_RAISE.get("CO", set()))
        if hand in open_range:
            return "RAISE", f"{hand} is in open-raise range for {pos}"
        return "FOLD", f"{hand} is outside open-raise range for {pos}"

    # Facing a raise
    if num_raises >= 1:
        # Facing a raise — consider 3-bet or call
        if hand in THREE_BET["value"]:
            return "3-BET", f"{hand} is a premium 3-bet for value"
        if hand in THREE_BET["bluff"] and pos in ("BTN", "CO", "SB"):
            return "3-BET", f"{hand} is a 3-bet bluff candidate from {pos}"

        # Calling range: broader than 3-bet, tighter than open
        call_range = OPEN_RAISE.get(pos, OPEN_RAISE.get("CO", set()))
        if hand in call_range:
            return "CALL", f"{hand} is strong enough to call a raise from {pos}"
        return "FOLD", f"{hand} is too weak to continue vs raise from {pos}"

    return "FOLD", f"{hand} — default fold"
