"""Widget displaying opponent HUD statistics."""

from textual.widget import Widget
from textual.reactive import reactive
from rich.text import Text
from rich.table import Table

from donflamingo.capture.models import TableState
from donflamingo.tracker.stats import PlayerStats


TYPE_COLORS = {
    "Fish": "red",
    "LAG-Fish": "red",
    "LAG": "dark_orange",
    "Loose-Passive": "dark_orange",
    "TAG": "green",
    "Weak-Tight": "yellow",
    "Nit": "dodger_blue2",
    "?": "dim",
}


class StatsPanel(Widget):
    """Displays opponent statistics in a HUD table."""

    DEFAULT_CSS = """
    StatsPanel {
        height: auto;
        min-height: 6;
    }
    """

    all_stats: reactive[dict] = reactive(dict)
    table_state: reactive = reactive(None)

    def render(self) -> Text:
        if not self.all_stats:
            return Text("Nessuna statistica disponibile.", style="dim italic")

        output = Text()
        output.append("STATISTICHE AVVERSARI\n", style="bold underline")

        # Header
        header = f"{'Nome':<18} {'Tipo':<10} {'VPIP':>5} {'PFR':>5} {'AF':>4} {'3B%':>5} {'WTSD':>5} {'Mani':>5}\n"
        output.append(header, style="bold")
        output.append("─" * 65 + "\n", style="dim")

        # Sort by hands played (most info first)
        sorted_stats = sorted(
            self.all_stats.values(),
            key=lambda s: s.hands_played,
            reverse=True,
        )

        # Show active players first
        active_names = set()
        if self.table_state:
            active_names = {
                p.name for p in self.table_state.players if not p.is_hero
            }

        for stats in sorted_stats:
            if stats.hands_played < 1:
                continue

            name = stats.player_name[:17]
            ptype = stats.player_type
            color = TYPE_COLORS.get(ptype, "dim")

            # Highlight active players
            if stats.player_name in active_names:
                prefix = "► "
            else:
                prefix = "  "

            vpip_str = f"{stats.vpip:5.1f}" if stats.hands_played >= 3 else "  --"
            pfr_str = f"{stats.pfr:5.1f}" if stats.hands_played >= 3 else "  --"
            af_str = f"{stats.af:4.1f}" if stats.hands_played >= 5 else " --"
            tb_str = f"{stats.three_bet_pct:5.1f}" if stats.three_bet_opportunities >= 3 else "  --"
            wtsd_str = f"{stats.wtsd_pct:5.1f}" if stats.wtsd_opportunities >= 3 else "  --"

            line = (
                f"{prefix}{name:<16} "
                f"{ptype:<10} "
                f"{vpip_str} {pfr_str} {af_str} {tb_str} {wtsd_str} "
                f"{stats.hands_played:5d}\n"
            )
            output.append(line, style=color)

        return output
