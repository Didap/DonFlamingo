"""Session tracker: detects hand transitions and accumulates player stats from frame diffs."""

from dataclasses import dataclass, field
from typing import Optional

from donflamingo.capture.models import TableState, PlayerState, Street
from donflamingo.tracker.stats import PlayerStats


@dataclass
class HandRecord:
    """Record of the current hand being tracked."""

    hand_number: int = 0
    street: Street = Street.UNKNOWN
    players_at_start: list[str] = field(default_factory=list)
    players_with_cards: set[str] = field(default_factory=set)
    preflop_raiser: Optional[str] = None
    preflop_raise_count: int = 0
    last_pot: float = 0.0
    last_stacks: dict[str, float] = field(default_factory=dict)
    flop_seen: bool = False
    hero_pnl: float = 0.0


class SessionTracker:
    """Tracks player statistics during a live session.

    Works by comparing consecutive TableState frames to detect
    player actions (bets, folds, raises) and hand transitions.
    """

    def __init__(self):
        self.player_stats: dict[str, PlayerStats] = {}
        self.current_hand: Optional[HandRecord] = None
        self.hand_count: int = 0
        self.session_pnl: float = 0.0
        self._prev_state: Optional[TableState] = None

    def get_stats(self, player_name: str) -> PlayerStats:
        """Get stats for a player, creating if needed."""
        if player_name not in self.player_stats:
            self.player_stats[player_name] = PlayerStats(player_name=player_name)
        return self.player_stats[player_name]

    def update(self, state: TableState) -> None:
        """Process a new frame. Detects hand transitions and updates stats."""
        if self._prev_state is None:
            self._prev_state = state
            if state.hero_cards:
                self._start_new_hand(state)
            return

        # Detect new hand
        if self._is_new_hand(state):
            self._finalize_current_hand(state)
            self._start_new_hand(state)
        else:
            self._update_current_hand(state)

        self._prev_state = state

    def _is_new_hand(self, state: TableState) -> bool:
        """Detect if a new hand has started by comparing with previous state."""
        prev = self._prev_state
        if prev is None:
            return state.hero_cards is not None

        # New hand indicators:
        # 1. Hero cards changed (new deal)
        if state.hero_cards and prev.hero_cards:
            if state.hero_cards != prev.hero_cards:
                return True

        # 2. Hero had no cards, now has cards (new deal after fold/end)
        if state.hero_cards and not prev.hero_cards:
            return True

        # 3. Board went from 5 cards (or showdown) back to 0
        if len(prev.board) >= 3 and len(state.board) == 0:
            return True

        # 4. Pot significantly decreased (chips distributed)
        if prev.pot > 0 and state.pot < prev.pot * 0.3 and state.hero_cards:
            return True

        return False

    def _start_new_hand(self, state: TableState) -> None:
        """Initialize tracking for a new hand."""
        self.hand_count += 1
        self.current_hand = HandRecord(
            hand_number=self.hand_count,
            street=state.street,
            players_at_start=[p.name for p in state.players],
            players_with_cards={p.name for p in state.players if p.has_cards},
            last_pot=state.pot,
            last_stacks={p.name: p.stack for p in state.players},
        )

        # Increment hands_played for all players
        for p in state.players:
            self.get_stats(p.name).hands_played += 1

    def _update_current_hand(self, state: TableState) -> None:
        """Update tracking within the current hand."""
        if self.current_hand is None:
            return

        prev = self._prev_state
        if prev is None:
            return

        hand = self.current_hand

        # Detect street change
        if state.street != hand.street and state.street != Street.UNKNOWN:
            if state.street == Street.FLOP:
                hand.flop_seen = True
            hand.street = state.street

        # Detect folds: player had cards before, doesn't now
        for p in state.players:
            prev_player = next((pp for pp in prev.players if pp.name == p.name), None)
            if prev_player and prev_player.has_cards and not p.has_cards:
                hand.players_with_cards.discard(p.name)

        # Detect bets/raises by comparing stacks
        for p in state.players:
            name = p.name
            prev_stack = hand.last_stacks.get(name, p.stack)
            stack_diff = prev_stack - p.stack

            if stack_diff > 0.01:  # player put money in
                stats = self.get_stats(name)

                # Determine if this is preflop or postflop
                if state.street == Street.PREFLOP:
                    # Check if it's a voluntary action (not blinds)
                    # Blinds are forced — but if stack decreased more than BB, it's voluntary
                    if stack_diff > 0.15:  # more than typical BB
                        stats.vpip_hands = max(stats.vpip_hands, 1)  # at least 1

                    # Detect raise (pot grew more than just a call)
                    pot_growth = state.pot - prev.pot
                    if pot_growth > stack_diff * 1.5:
                        stats.pfr_hands += 1
                        hand.preflop_raise_count += 1
                        if hand.preflop_raise_count >= 2:
                            stats.three_bet_opportunities += 1
                            stats.three_bet_hands += 1
                else:
                    # Postflop action
                    if state.pot > prev.pot + stack_diff * 0.5:
                        stats.total_bets += 1
                    else:
                        stats.total_calls += 1

        # Update stacks
        hand.last_stacks = {p.name: p.stack for p in state.players}
        hand.last_pot = state.pot

    def _finalize_current_hand(self, new_state: TableState) -> None:
        """Finalize stats when a hand ends."""
        if self.current_hand is None:
            return

        hand = self.current_hand

        # Track WTSD for players who saw the flop
        if hand.flop_seen:
            for name in hand.players_with_cards:
                stats = self.get_stats(name)
                stats.wtsd_opportunities += 1
                # If they still have cards at end of hand, they went to showdown
                if hand.street in (Street.RIVER, Street.SHOWDOWN):
                    stats.wtsd_hands += 1

        # Calculate hero P&L
        hero_state = new_state.hero
        if hero_state and hero_state.name in hand.last_stacks:
            start_stack = hand.last_stacks.get(hero_state.name, 0)
            # We'll use the new state's stack as the end stack
            # (it's the stack at the start of the NEW hand)
            end_stack = hero_state.stack
            pnl = end_stack - start_stack
            self.session_pnl += pnl
