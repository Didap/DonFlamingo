"""Expected Value calculations."""


def call_ev(equity: float, pot: float, call_amount: float) -> float:
    """EV of calling.

    EV = equity * (pot + call) - call
    Positive = profitable call.

    Args:
        equity: Win probability (0.0 to 1.0)
        pot: Current pot size
        call_amount: Amount to call
    """
    if call_amount <= 0:
        return 0.0
    return equity * (pot + call_amount) - call_amount


def raise_ev(
    equity: float,
    fold_equity: float,
    pot: float,
    raise_amount: float,
) -> float:
    """EV of raising, accounting for fold equity.

    EV = fold_equity * pot + (1 - fold_equity) * (equity * new_pot - raise)

    Args:
        equity: Win probability if called (0.0 to 1.0)
        fold_equity: Probability opponent folds (0.0 to 1.0)
        pot: Current pot size
        raise_amount: Amount we're raising to (total, not additional)
    """
    ev_when_folds = pot
    new_pot = pot + raise_amount * 2  # opponent matches our raise
    ev_when_called = equity * new_pot - raise_amount
    return fold_equity * ev_when_folds + (1 - fold_equity) * ev_when_called


def fold_ev() -> float:
    """EV of folding is always 0 (we lose nothing more)."""
    return 0.0
