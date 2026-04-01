"""Pot odds and implied odds calculation."""


def pot_odds(pot: float, call_amount: float) -> float:
    """Calculate pot odds as a percentage.

    pot_odds = call / (pot + call)
    Example: pot=2.00, call=1.00 → 33.3% (need 33.3% equity to break even)
    """
    if call_amount <= 0:
        return 0.0
    return call_amount / (pot + call_amount) * 100


def pot_odds_ratio(pot: float, call_amount: float) -> str:
    """Express pot odds as a ratio (e.g., '3.0:1')."""
    if call_amount <= 0:
        return "inf:1"
    ratio = pot / call_amount
    return f"{ratio:.1f}:1"


def required_equity(pot: float, call_amount: float) -> float:
    """Minimum equity (%) needed to profitably call."""
    return pot_odds(pot, call_amount)


def is_profitable_call(equity_pct: float, pot: float, call_amount: float) -> bool:
    """Check if calling is profitable given our equity."""
    return equity_pct > pot_odds(pot, call_amount)
