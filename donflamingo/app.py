"""DonFlamingo - Main Textual application."""

import asyncio
import time
from pathlib import Path

from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import Header, Footer

from donflamingo.capture.window import capture_pokerstars, find_pokerstars_window
from donflamingo.capture.table_reader import TableReader
from donflamingo.capture.models import TableState
from donflamingo.tracker.tracker import SessionTracker
from donflamingo.advisor.advisor import Advisor
from donflamingo.ui.widgets.hand_display import HandDisplay
from donflamingo.ui.widgets.advice_panel import AdvicePanel
from donflamingo.ui.widgets.stats_panel import StatsPanel
from donflamingo.ui.widgets.session_panel import SessionPanel
from donflamingo.config import CAPTURE_INTERVAL_MS


class DonFlamingoApp(App):
    """Real-time poker analysis TUI for PokerStars."""

    TITLE = "DonFlamingo"
    SUB_TITLE = "Poker Analysis"
    CSS_PATH = Path(__file__).parent / "ui" / "theme.tcss"

    BINDINGS = [
        ("q", "quit", "Esci"),
        ("r", "refresh", "Aggiorna"),
    ]

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.table_reader = TableReader()
        self.tracker = SessionTracker()
        self.advisor = Advisor(self.tracker)
        self._running = True

    def compose(self) -> ComposeResult:
        yield Header()
        yield HandDisplay(id="hand-display")
        yield AdvicePanel(id="advice-panel")
        yield StatsPanel(id="stats-panel")
        yield SessionPanel(id="session-panel")
        yield Footer()

    def on_mount(self) -> None:
        self.session_panel.add_log("DonFlamingo avviato!")
        self.session_panel.add_log("Cerco finestra PokerStars...")
        self.run_worker(self._capture_loop, thread=True)

    @property
    def hand_display(self) -> HandDisplay:
        return self.query_one("#hand-display", HandDisplay)

    @property
    def advice_panel(self) -> AdvicePanel:
        return self.query_one("#advice-panel", AdvicePanel)

    @property
    def stats_panel(self) -> StatsPanel:
        return self.query_one("#stats-panel", StatsPanel)

    @property
    def session_panel(self) -> SessionPanel:
        return self.query_one("#session-panel", SessionPanel)

    async def _capture_loop(self) -> None:
        """Main capture loop running in a background worker."""
        interval = CAPTURE_INTERVAL_MS / 1000.0
        consecutive_failures = 0

        while self._running:
            try:
                start = time.time()

                # Capture PokerStars window
                result = capture_pokerstars()
                if result is None:
                    consecutive_failures += 1
                    if consecutive_failures <= 3 or consecutive_failures % 20 == 0:
                        self.call_from_thread(
                            self._update_status,
                            "PokerStars non trovato. Apri un tavolo...",
                        )
                    await asyncio.sleep(2.0)
                    continue

                consecutive_failures = 0
                window_info, image = result

                # Read table state from screenshot
                state = self.table_reader.read(image)

                # Update tracker
                self.tracker.update(state)

                # Get recommendation
                rec = self.advisor.analyze(state)

                # Update UI from main thread
                self.call_from_thread(self._update_ui, state, rec)

                elapsed = time.time() - start
                self.call_from_thread(
                    self._update_status,
                    f"Live - {elapsed*1000:.0f}ms/ciclo - {window_info.title}",
                )

                # Wait for next cycle
                sleep_time = max(0, interval - elapsed)
                await asyncio.sleep(sleep_time)

            except Exception as e:
                self.call_from_thread(
                    self._update_status, f"Errore: {str(e)[:60]}"
                )
                self.call_from_thread(
                    self.session_panel.add_log, f"ERRORE: {e}"
                )
                await asyncio.sleep(2.0)

    def _update_ui(self, state: TableState, rec) -> None:
        """Update all UI widgets with new data."""
        # Hand display
        self.hand_display.state = state
        if rec:
            self.hand_display.equity_pct = rec.equity_pct

        # Advice panel
        self.advice_panel.recommendation = rec

        # Stats panel
        self.stats_panel.all_stats = dict(self.tracker.player_stats)
        self.stats_panel.table_state = state

        # Session panel
        self.session_panel.hands_played = self.tracker.hand_count
        self.session_panel.session_pnl = self.tracker.session_pnl

    def _update_status(self, status: str) -> None:
        self.session_panel.capture_status = status

    def action_refresh(self) -> None:
        """Force a refresh."""
        self.session_panel.add_log("Aggiornamento manuale...")

    def action_quit(self) -> None:
        self._running = False
        self.exit()


def main():
    app = DonFlamingoApp()
    app.run()


if __name__ == "__main__":
    main()
