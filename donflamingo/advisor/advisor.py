"""Decision engine: combines poker math + opponent stats → recommendation."""

from dataclasses import dataclass, field
from typing import Optional
from concurrent.futures import ThreadPoolExecutor

from donflamingo.capture.models import TableState, Street
from donflamingo.engine import evaluator, equity, odds, ev
from donflamingo.engine.odds import pot_odds, pot_odds_ratio, required_equity
from donflamingo.engine.ev import call_ev, raise_ev, fold_ev
from donflamingo.tracker.stats import PlayerStats
from donflamingo.tracker.tracker import SessionTracker
from donflamingo.advisor.preflop import get_preflop_action
from donflamingo.advisor.postflop import count_outs, categorize_hand, quick_equity_from_outs


@dataclass
class Recommendation:
    action: str           # "FOLD", "CALL", "RAISE", "CHECK", "BET"
    confidence: str       # "HIGH", "MEDIUM", "LOW"
    reasoning: list[str] = field(default_factory=list)
    equity_pct: float = 0.0
    pot_odds_pct: float = 0.0
    ev_call: float = 0.0
    ev_raise: float = 0.0
    ev_fold: float = 0.0
    hand_class: str = ""
    outs: int = 0
    draw_descriptions: list[str] = field(default_factory=list)


_executor = ThreadPoolExecutor(max_workers=2)


class Advisor:
    """Produces recommendations based on current table state and player stats."""

    def __init__(self, tracker: SessionTracker):
        self.tracker = tracker
        self._last_equity: Optional[float] = None

    def analyze(self, state: TableState) -> Optional[Recommendation]:
        """Analyze the current table state and return a recommendation.

        Returns None if there's not enough info (no hero cards, etc.).
        """
        if not state.hero_cards:
            return None

        if state.street == Street.PREFLOP:
            return self._analyze_preflop(state)
        return self._analyze_postflop(state)

    def _analyze_preflop(self, state: TableState) -> Recommendation:
        """Preflop analysis: range-based + opponent stats."""
        hero = state.hero
        position = hero.position if hero else "CO"

        facing_raise = state.bet_to_call > 0.10  # more than BB
        action, reason = get_preflop_action(
            state.hero_cards,
            position,
            facing_raise=facing_raise,
        )

        rec = Recommendation(
            action=action,
            confidence="HIGH",
            reasoning=[reason],
        )

        # Calculate pot odds if facing a bet
        if state.bet_to_call > 0:
            rec.pot_odds_pct = pot_odds(state.pot, state.bet_to_call)
            rec.reasoning.append(
                f"Pot odds: {rec.pot_odds_pct:.1f}% ({pot_odds_ratio(state.pot, state.bet_to_call)})"
            )

        # Add opponent insights
        self._add_opponent_insights(state, rec)

        return rec

    def _analyze_postflop(self, state: TableState) -> Recommendation:
        """Postflop analysis: equity + pot odds + EV + opponent stats."""
        rec = Recommendation(action="CHECK", confidence="MEDIUM")

        # Hand evaluation
        if state.board:
            rec.hand_class = evaluator.hand_class(state.hero_cards, state.board)
            hand_pct = evaluator.hand_percentile(state.hero_cards, state.board)
            rec.reasoning.append(f"Hand: {rec.hand_class} (top {(1-hand_pct)*100:.0f}%)")

        # Count outs and draws
        rec.outs, rec.draw_descriptions = count_outs(state.hero_cards, state.board)
        if rec.draw_descriptions:
            rec.reasoning.append("Draws: " + ", ".join(rec.draw_descriptions))

        # Equity calculation
        num_opp = max(state.num_active_players - 1, 1)
        try:
            rec.equity_pct = equity.calculate_equity(
                state.hero_cards,
                state.board,
                num_opponents=num_opp,
                iterations=5000,  # fast enough for real-time
            ) * 100
        except Exception:
            # Fallback to outs-based estimate
            cards_to_come = 2 if state.street == Street.FLOP else 1
            rec.equity_pct = quick_equity_from_outs(rec.outs, cards_to_come) * 100

        rec.reasoning.append(f"Equity: {rec.equity_pct:.1f}% vs {num_opp} opponent(s)")
        self._last_equity = rec.equity_pct

        # Decision based on pot odds vs equity
        if state.bet_to_call > 0:
            rec.pot_odds_pct = pot_odds(state.pot, state.bet_to_call)
            rec.ev_call = call_ev(rec.equity_pct / 100, state.pot, state.bet_to_call)
            rec.ev_fold = fold_ev()

            rec.reasoning.append(
                f"Pot odds: {rec.pot_odds_pct:.1f}% ({pot_odds_ratio(state.pot, state.bet_to_call)})"
            )
            rec.reasoning.append(f"EV(call): {rec.ev_call:+.2f}€")

            if rec.ev_call > 0:
                hand_cat = categorize_hand(
                    state.hero_cards, state.board, rec.hand_class
                )
                if hand_cat in ("monster", "strong"):
                    rec.action = "RAISE"
                    rec.confidence = "HIGH"
                    rec.reasoning.append("Strong hand — raise for value")
                    # Estimate raise EV
                    fold_eq = self._estimate_fold_equity(state)
                    rec.ev_raise = raise_ev(
                        rec.equity_pct / 100,
                        fold_eq,
                        state.pot,
                        state.bet_to_call * 2.5,
                    )
                    rec.reasoning.append(f"EV(raise): {rec.ev_raise:+.2f}€")
                else:
                    rec.action = "CALL"
                    rec.confidence = "HIGH" if rec.equity_pct > rec.pot_odds_pct + 10 else "MEDIUM"
                    rec.reasoning.append("+EV call: equity > pot odds")
            else:
                # Check for implied odds with draws
                if rec.outs >= 8 and state.street == Street.FLOP:
                    rec.action = "CALL"
                    rec.confidence = "MEDIUM"
                    rec.reasoning.append("Implied odds: strong draw on flop")
                else:
                    rec.action = "FOLD"
                    rec.confidence = "HIGH" if rec.equity_pct < rec.pot_odds_pct - 10 else "MEDIUM"
                    rec.reasoning.append("-EV call: fold and save chips")
        else:
            # No bet to call — check or bet?
            hand_cat = categorize_hand(
                state.hero_cards, state.board, rec.hand_class
            )
            if hand_cat in ("monster", "strong"):
                rec.action = "BET"
                rec.confidence = "HIGH"
                rec.reasoning.append("Strong hand — bet for value")
            elif hand_cat == "medium":
                rec.action = "CHECK"
                rec.confidence = "MEDIUM"
                rec.reasoning.append("Medium hand — check for pot control")
            elif rec.outs >= 8:
                rec.action = "BET"
                rec.confidence = "MEDIUM"
                rec.reasoning.append("Semi-bluff with strong draw")
            else:
                rec.action = "CHECK"
                rec.confidence = "HIGH"
                rec.reasoning.append("Weak hand — check and evaluate")

        # Add opponent insights
        self._add_opponent_insights(state, rec)

        return rec

    def _estimate_fold_equity(self, state: TableState) -> float:
        """Estimate how likely opponents are to fold to a raise."""
        # Use opponent stats if available, otherwise default
        active_opponents = [
            p for p in state.players if p.has_cards and not p.is_hero
        ]
        if not active_opponents:
            return 0.3

        total_fold_rate = 0.0
        counted = 0
        for opp in active_opponents:
            stats = self.tracker.player_stats.get(opp.name)
            if stats and stats.hands_played >= 5:
                # Higher VPIP = less likely to fold
                fold_rate = max(0.1, 1.0 - stats.vpip / 100)
                total_fold_rate += fold_rate
                counted += 1

        if counted == 0:
            return 0.35  # default fold equity

        return total_fold_rate / counted

    def _add_opponent_insights(self, state: TableState, rec: Recommendation) -> None:
        """Add opponent profiling insights to the recommendation."""
        active_opponents = [
            p for p in state.players if p.has_cards and not p.is_hero
        ]

        for opp in active_opponents:
            stats = self.tracker.player_stats.get(opp.name)
            if stats and stats.hands_played >= 5:
                ptype = stats.player_type
                rec.reasoning.append(
                    f"{opp.name}: {ptype} "
                    f"(VPIP {stats.vpip:.0f}%, PFR {stats.pfr:.0f}%, "
                    f"AF {stats.af:.1f}, {stats.hands_played} mani)"
                )
