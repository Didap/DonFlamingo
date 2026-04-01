"""Widget displaying current hand info: hero cards, board, pot, equity."""

from typing import Union, List, Tuple, Sequence

from textual.widget import Widget
from textual.reactive import reactive
from rich.text import Text
from rich.table import Table

from donflamingo.capture.models import TableState, Card, Suit, Street


SUIT_SYMBOLS = {
    Suit.SPADES: "♠",
    Suit.HEARTS: "♥",
    Suit.DIAMONDS: "♦",
    Suit.CLUBS: "♣",
}

SUIT_COLORS = {
    Suit.SPADES: "white",
    Suit.HEARTS: "red",
    Suit.DIAMONDS: "dodger_blue2",
    Suit.CLUBS: "green",
}


def format_card(card: Card) -> Text:
    """Format a card with colored suit symbol."""
    color = SUIT_COLORS[card.suit]
    symbol = SUIT_SYMBOLS[card.suit]
    return Text(f"[{card.rank}{symbol}]", style=f"bold {color}")


def format_cards(cards: Sequence[Card]) -> Text:
    """Format multiple cards."""
    result = Text()
    for i, card in enumerate(cards):
        if i > 0:
            result.append(" ")
        result.append_text(format_card(card))
    return result


class HandDisplay(Widget):
    """Displays current hand information."""

    DEFAULT_CSS = """
    HandDisplay {
        height: auto;
        min-height: 10;
    }
    """

    state: reactive = reactive(None)
    equity_pct: reactive[float] = reactive(0.0)

    def render(self) -> Text:
        s = self.state
        if s is None:
            return Text("In attesa di PokerStars...", style="dim italic")

        output = Text()
        output.append("MANO CORRENTE\n", style="bold underline")

        # Street
        street_names = {
            Street.PREFLOP: "Preflop",
            Street.FLOP: "Flop",
            Street.TURN: "Turn",
            Street.RIVER: "River",
            Street.SHOWDOWN: "Showdown",
            Street.UNKNOWN: "...",
        }
        output.append(f"Street: {street_names.get(s.street, '...')}\n")

        # Hero cards
        if s.hero_cards:
            output.append("Carte: ")
            output.append_text(format_cards(s.hero_cards))
            output.append("\n")
        else:
            output.append("Carte: --\n", style="dim")

        # Board
        if s.board:
            output.append("Board: ")
            output.append_text(format_cards(s.board))
            output.append("\n")
        else:
            output.append("Board: --\n", style="dim")

        # Pot
        output.append(f"Pot: {s.pot:.1f} BB\n", style="bold")

        # Contributo (how much hero put in)
        if s.contributo > 0:
            output.append(f"Contributo: {s.contributo:.1f} BB\n", style="cyan")

        # Bet to call
        if s.bet_to_call > 0:
            output.append(f"Da chiamare: {s.bet_to_call:.1f} BB\n", style="yellow")

        # Equity bar
        if self.equity_pct > 0:
            bar_width = 20
            filled = int(self.equity_pct / 100 * bar_width)
            bar = "█" * filled + "░" * (bar_width - filled)
            eq_color = "green" if self.equity_pct > 50 else "yellow" if self.equity_pct > 30 else "red"
            output.append(f"Equity: {bar} {self.equity_pct:.1f}%\n", style=eq_color)

        # Active players
        active = s.num_active_players
        output.append(f"Giocatori attivi: {active}\n", style="dim")

        # Hero's turn indicator
        if s.hero_to_act:
            output.append("\n>>> IL TUO TURNO <<<\n", style="bold reverse")

        return output
