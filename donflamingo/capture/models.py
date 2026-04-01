"""Data models for table state captured from screen."""

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional, List, Tuple
import time


class Suit(str, Enum):
    SPADES = "s"
    HEARTS = "h"
    DIAMONDS = "d"
    CLUBS = "c"


class Street(str, Enum):
    PREFLOP = "preflop"
    FLOP = "flop"
    TURN = "turn"
    RIVER = "river"
    SHOWDOWN = "showdown"
    UNKNOWN = "unknown"


VALID_RANKS = {"2", "3", "4", "5", "6", "7", "8", "9", "T", "J", "Q", "K", "A"}


@dataclass(frozen=True)
class Card:
    rank: str  # A, K, Q, J, T, 9, 8, 7, 6, 5, 4, 3, 2
    suit: Suit

    def __str__(self) -> str:
        return f"{self.rank}{self.suit.value}"

    def to_treys(self) -> str:
        """Convert to treys format: 'As', 'Kh', etc."""
        return f"{self.rank}{self.suit.value}"

    def to_eval7(self) -> str:
        """Convert to eval7 format: 'As', 'Kh', etc."""
        return f"{self.rank}{self.suit.value}"


@dataclass
class PlayerState:
    name: str
    stack: float
    seat: int
    bet: float = 0.0
    is_hero: bool = False
    has_cards: bool = False
    position: str = ""  # BTN, SB, BB, UTG, MP, CO
    cards: Optional[Tuple["Card", "Card"]] = None  # only for hero or showdown


@dataclass
class TableState:
    hero_cards: Optional[Tuple[Card, Card]] = None
    board: List[Card] = field(default_factory=list)
    pot: float = 0.0
    contributo: float = 0.0  # how much hero has put in this hand
    players: List[PlayerState] = field(default_factory=list)
    street: Street = Street.UNKNOWN
    hero_to_act: bool = False
    bet_to_call: float = 0.0
    raise_amount: float = 0.0
    timestamp: float = field(default_factory=time.time)
    dealer_seat: int = -1

    @property
    def num_active_players(self) -> int:
        return sum(1 for p in self.players if p.has_cards)

    @property
    def hero(self) -> Optional[PlayerState]:
        for p in self.players:
            if p.is_hero:
                return p
        return None

    def get_street_from_board(self) -> Street:
        n = len(self.board)
        if n == 0:
            return Street.PREFLOP
        if n == 3:
            return Street.FLOP
        if n == 4:
            return Street.TURN
        if n == 5:
            return Street.RIVER
        return Street.UNKNOWN
