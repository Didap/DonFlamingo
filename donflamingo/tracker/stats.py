"""Player statistics tracked during a session."""

from dataclasses import dataclass


@dataclass
class PlayerStats:
    """Accumulated statistics for a single player within the current session."""

    player_name: str
    hands_played: int = 0

    # Preflop
    vpip_hands: int = 0          # Voluntarily Put $ In Pot
    pfr_hands: int = 0           # Preflop Raise
    three_bet_opportunities: int = 0
    three_bet_hands: int = 0
    fold_to_3bet_opportunities: int = 0
    fold_to_3bet_hands: int = 0

    # Postflop
    cbet_opportunities: int = 0  # Was PFR aggressor, saw flop
    cbet_hands: int = 0          # Actually c-bet on flop
    fold_to_cbet_opportunities: int = 0
    fold_to_cbet_hands: int = 0

    # Aggression
    total_bets: int = 0
    total_raises: int = 0
    total_calls: int = 0

    # Showdown
    wtsd_opportunities: int = 0  # Saw flop
    wtsd_hands: int = 0          # Went to Showdown
    wsd_hands: int = 0           # Won at Showdown

    @property
    def vpip(self) -> float:
        """VPIP percentage. Fish > 40, Reg ~22-28, Nit < 18."""
        if self.hands_played == 0:
            return 0.0
        return self.vpip_hands / self.hands_played * 100

    @property
    def pfr(self) -> float:
        """PFR percentage. LAG > 25, TAG ~18-22, Passive < 12."""
        if self.hands_played == 0:
            return 0.0
        return self.pfr_hands / self.hands_played * 100

    @property
    def af(self) -> float:
        """Aggression Factor. Aggressive > 2.5, Passive < 1.0."""
        if self.total_calls == 0:
            return float(self.total_bets + self.total_raises) if (self.total_bets + self.total_raises) > 0 else 0.0
        return (self.total_bets + self.total_raises) / self.total_calls

    @property
    def three_bet_pct(self) -> float:
        if self.three_bet_opportunities == 0:
            return 0.0
        return self.three_bet_hands / self.three_bet_opportunities * 100

    @property
    def fold_to_3bet_pct(self) -> float:
        if self.fold_to_3bet_opportunities == 0:
            return 0.0
        return self.fold_to_3bet_hands / self.fold_to_3bet_opportunities * 100

    @property
    def cbet_pct(self) -> float:
        if self.cbet_opportunities == 0:
            return 0.0
        return self.cbet_hands / self.cbet_opportunities * 100

    @property
    def fold_to_cbet_pct(self) -> float:
        if self.fold_to_cbet_opportunities == 0:
            return 0.0
        return self.fold_to_cbet_hands / self.fold_to_cbet_opportunities * 100

    @property
    def wtsd_pct(self) -> float:
        """Went To Showdown %. High > 30, Low < 22."""
        if self.wtsd_opportunities == 0:
            return 0.0
        return self.wtsd_hands / self.wtsd_opportunities * 100

    @property
    def wsd_pct(self) -> float:
        """Won at Showdown %."""
        if self.wtsd_hands == 0:
            return 0.0
        return self.wsd_hands / self.wtsd_hands * 100

    @property
    def player_type(self) -> str:
        """Classify player type based on VPIP/PFR."""
        if self.hands_played < 8:
            return "?"
        v, p = self.vpip, self.pfr
        if v > 40:
            return "Fish" if p < 15 else "LAG-Fish"
        if v > 28:
            return "LAG" if p > 22 else "Loose-Passive"
        if v > 18:
            return "TAG" if p > 15 else "Weak-Tight"
        return "Nit"
