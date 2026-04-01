"""Widget displaying the advisor's recommendation."""

from textual.widget import Widget
from textual.reactive import reactive
from rich.text import Text

from donflamingo.advisor.advisor import Recommendation


ACTION_STYLES = {
    "FOLD": ("bold red", "✗"),
    "CALL": ("bold yellow", "→"),
    "RAISE": ("bold green", "↑"),
    "3-BET": ("bold green", "↑↑"),
    "BET": ("bold green", "↑"),
    "CHECK": ("dim", "–"),
}


class AdvicePanel(Widget):
    """Displays the current recommendation with reasoning."""

    DEFAULT_CSS = """
    AdvicePanel {
        height: auto;
        min-height: 10;
    }
    """

    recommendation: reactive = reactive(None)

    def render(self) -> Text:
        rec = self.recommendation
        if rec is None:
            return Text("In attesa della mano...", style="dim italic")

        output = Text()
        output.append("RACCOMANDAZIONE\n", style="bold underline")

        # Main action
        style, icon = ACTION_STYLES.get(rec.action, ("bold", "?"))
        output.append(f"\n  {icon} {rec.action}", style=style)
        output.append(f"  [{rec.confidence}]\n", style="dim")

        # Hand class
        if rec.hand_class:
            output.append(f"\n  Mano: {rec.hand_class}\n")

        # Key numbers
        if rec.equity_pct > 0:
            eq_style = "green" if rec.equity_pct > 50 else "yellow" if rec.equity_pct > 30 else "red"
            output.append(f"  Equity: {rec.equity_pct:.1f}%\n", style=eq_style)

        if rec.pot_odds_pct > 0:
            output.append(f"  Pot Odds: {rec.pot_odds_pct:.1f}%\n")

        if rec.ev_call != 0:
            ev_style = "green" if rec.ev_call > 0 else "red"
            output.append(f"  EV(call): {rec.ev_call:+.1f} BB\n", style=ev_style)

        if rec.ev_raise != 0:
            ev_style = "green" if rec.ev_raise > 0 else "red"
            output.append(f"  EV(raise): {rec.ev_raise:+.1f} BB\n", style=ev_style)

        # Draws
        if rec.draw_descriptions:
            output.append(f"  Outs: {rec.outs}\n")

        # Reasoning
        output.append("\n  Motivi:\n", style="bold")
        for reason in rec.reasoning:
            output.append(f"  · {reason}\n")

        return output
