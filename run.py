#!/usr/bin/env python3
"""DonFlamingo - Real-time poker analysis for PokerStars.

On startup:
1. Asks for your PokerStars username
2. Captures the table and calibrates
3. Shows what it sees (hero, cards, pot, players)
4. If OK → starts real-time analysis
"""

import sys
import os
import time

sys.path.insert(0, os.path.dirname(__file__))

from donflamingo.capture.window import find_pokerstars_windows, capture_window
from donflamingo.capture.ocr import ocr_image
from donflamingo.capture.table_reader import TableReader
from donflamingo.capture.card_reader import read_cards
from donflamingo.capture.regions import Region


def print_banner():
    print("\033[1;33m")
    print("  ╔══════════════════════════════════════╗")
    print("  ║        DonFlamingo  v0.1             ║")
    print("  ║   Real-time Poker Analysis           ║")
    print("  ╚══════════════════════════════════════╝")
    print("\033[0m")


def ask_username() -> str:
    print("\033[1mInserisci il tuo username PokerStars:\033[0m")
    name = input("  > ").strip()
    if not name:
        print("  Username vuoto, esco.")
        sys.exit(1)
    return name


def wait_for_pokerstars():
    print("\n\033[33mCerco finestra PokerStars...\033[0m")
    while True:
        windows = find_pokerstars_windows()
        if windows:
            w = max(windows, key=lambda w: w.width * w.height)
            print(f"  \033[32mTrovata!\033[0m {w.width}x{w.height} — {w.title[:60]}")
            return w
        print("  PokerStars non trovato. Apri un tavolo...")
        print("  (Ctrl+C per uscire)")
        try:
            time.sleep(3)
        except KeyboardInterrupt:
            sys.exit(0)


def calibrate(window, hero_name: str) -> bool:
    """Capture and show what we detect. Returns True if hero found."""
    print(f"\n\033[33mCalibrazione in corso...\033[0m")
    image = capture_window(window.window_id)
    print(f"  Screenshot: {image.size[0]}x{image.size[1]} px")

    reader = TableReader(hero_name=hero_name)
    state = reader.read(image)

    # Show results
    print(f"\n  \033[1m--- RILEVAMENTO ---\033[0m")

    # Hero
    hero_found = any(p.is_hero for p in state.players)
    if hero_found:
        hero = next(p for p in state.players if p.is_hero)
        print(f"  \033[32mHero: {hero.name} (€{hero.stack:.2f})\033[0m")
    else:
        print(f"  \033[31mHero '{hero_name}' NON trovato!\033[0m")
        print(f"  Giocatori rilevati:")
        for p in state.players:
            print(f"    - {p.name} (€{p.stack:.2f})")
        print(f"  \033[33mPossibili cause:\033[0m")
        print(f"    1. Username scritto diversamente")
        print(f"    2. PokerStars mostra un overlay (Fold/Chiama) sul tuo nome")
        print(f"    3. Non sei seduto al tavolo")

    # Cards
    if state.hero_cards:
        print(f"  \033[32mLe tue carte: {state.hero_cards[0]} {state.hero_cards[1]}\033[0m")
    else:
        print(f"  \033[33mCarte hero: non visibili (normale se non hai carte)\033[0m")

    # Board
    if state.board:
        board_str = " ".join(str(c) for c in state.board)
        print(f"  \033[32mBoard: {board_str}\033[0m")
    else:
        print(f"  Board: vuoto")

    # Pot
    print(f"  Pot: €{state.pot:.2f}")

    # Players
    print(f"  Giocatori: {len(state.players)}")
    for p in state.players:
        mark = " \033[32m<-- TU\033[0m" if p.is_hero else ""
        print(f"    {p.name:<18} €{p.stack:.2f}{mark}")

    # Action
    if state.hero_to_act:
        print(f"  \033[1;33mE' il tuo turno!\033[0m Call: €{state.bet_to_call:.2f}")

    return hero_found


def main():
    print_banner()

    # Step 1: Ask username
    hero_name = ask_username()

    # Step 2: Find PokerStars
    window = wait_for_pokerstars()

    # Step 3: Calibrate
    while True:
        found = calibrate(window, hero_name)

        if found:
            print(f"\n\033[32mCalibrazione OK!\033[0m")
            print(f"Premi INVIO per avviare l'analisi in tempo reale...")
            print(f"(oppure 'r' per ricalibrare, 'q' per uscire)")
        else:
            print(f"\n\033[33mHero non trovato.\033[0m")
            print(f"Premi 'r' per riprovare, 'n' per cambiare nome, 'q' per uscire")

        try:
            choice = input("  > ").strip().lower()
        except (KeyboardInterrupt, EOFError):
            sys.exit(0)

        if choice == "q":
            sys.exit(0)
        elif choice == "n":
            hero_name = ask_username()
            window = wait_for_pokerstars()
            continue
        elif choice == "r" or not found:
            # Refresh window info
            windows = find_pokerstars_windows()
            if windows:
                window = max(windows, key=lambda w: w.width * w.height)
            continue
        else:
            # Start the app
            break

    # Step 4: Launch TUI
    print(f"\n\033[33mAvvio DonFlamingo...\033[0m\n")

    # Update config with the hero name
    from donflamingo import config
    config.HERO_NAME = hero_name

    from donflamingo.app import DonFlamingoApp
    app = DonFlamingoApp()
    # Pass the hero name to the table reader
    app.table_reader = TableReader(hero_name=hero_name)
    app.run()


if __name__ == "__main__":
    main()
