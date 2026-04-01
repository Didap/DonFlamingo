"""Widget displaying session stats and action log."""

from collections import deque

from textual.widget import Widget
from textual.reactive import reactive
from rich.text import Text


class SessionPanel(Widget):
    """Displays session statistics and recent action log."""

    DEFAULT_CSS = """
    SessionPanel {
        height: 1fr;
        min-height: 5;
    }
    """

    hands_played: reactive[int] = reactive(0)
    session_pnl: reactive[float] = reactive(0.0)
    capture_status: reactive[str] = reactive("Avvio...")

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.log_lines: deque[str] = deque(maxlen=50)

    def add_log(self, message: str) -> None:
        self.log_lines.append(message)
        self.refresh()

    def render(self) -> Text:
        output = Text()
        output.append("SESSIONE\n", style="bold underline")

        # Session stats
        output.append(f"  Mani giocate: {self.hands_played}\n")

        pnl_style = "green" if self.session_pnl >= 0 else "red"
        output.append(
            f"  P&L: {self.session_pnl:+.2f}€\n",
            style=pnl_style,
        )

        if self.hands_played > 0:
            bb_per_100 = (self.session_pnl / 0.10) / max(self.hands_played, 1) * 100
            output.append(f"  BB/100: {bb_per_100:+.1f}\n", style=pnl_style)

        output.append(f"\n  Status: {self.capture_status}\n", style="dim")

        # Recent log
        if self.log_lines:
            output.append("\n  Log:\n", style="bold")
            for line in list(self.log_lines)[-8:]:
                output.append(f"  {line}\n", style="dim")

        return output
