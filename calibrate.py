#!/usr/bin/env python3
"""DonFlamingo Calibration Tool.

Captures a PokerStars screenshot, runs OCR, and shows what was detected.
Helps verify that the tool can see and read the table correctly.

Usage: python3 calibrate.py [hero_name]
"""

import sys
import os

# Add project to path
sys.path.insert(0, os.path.dirname(__file__))

from donflamingo.capture.window import find_pokerstars_windows, capture_window
from donflamingo.capture.ocr import ocr_image, parse_amount
from donflamingo.capture.table_reader import TableReader, _fuzzy_match, _is_player_name, _is_amount
from donflamingo.config import HERO_NAME


def main():
    hero_name = sys.argv[1] if len(sys.argv) > 1 else HERO_NAME

    print("=" * 60)
    print("  DonFlamingo - Calibrazione")
    print("=" * 60)
    print()

    # Step 1: Find PokerStars windows
    print("[1] Cerco finestre PokerStars...")
    windows = find_pokerstars_windows()
    if not windows:
        print("  ERRORE: PokerStars non trovato!")
        print("  Assicurati che PokerStars sia aperto con un tavolo visibile.")
        print("  Verifica che il terminale abbia il permesso 'Screen Recording'")
        print("  in Impostazioni di Sistema > Privacy e Sicurezza.")
        return 1

    for w in windows:
        print(f"  Trovata: {w.title[:70]}")
        print(f"  Dimensioni: {w.width}x{w.height} punti")
        print(f"  Window ID: {w.window_id}")

    # Use largest window
    window = max(windows, key=lambda w: w.width * w.height)
    print(f"\n  Uso finestra principale: {window.width}x{window.height}")

    # Step 2: Capture screenshot
    print("\n[2] Cattura screenshot...")
    image = capture_window(window.window_id)
    print(f"  Screenshot: {image.size[0]}x{image.size[1]} pixel")

    # Save for reference
    save_path = "/tmp/donflamingo_calibrate.png"
    image.save(save_path)
    print(f"  Salvato in: {save_path}")

    # Step 3: Full OCR
    print("\n[3] OCR in corso...")
    results = ocr_image(image)
    print(f"  Trovati {len(results)} elementi di testo")

    # Step 4: Find hero
    print(f"\n[4] Cerco hero '{hero_name}'...")
    hero_found = None
    for r in results:
        if _fuzzy_match(r.text, hero_name):
            hero_found = r
            print(f"  TROVATO: '{r.text}' a posizione ({r.x:.3f}, {r.y:.3f})")
            break

    if not hero_found:
        print(f"  NON TROVATO!")
        print(f"  Nomi rilevati:")
        for r in results:
            if _is_player_name(r.text) and r.y < 0.85 and r.y > 0.10:
                print(f"    '{r.text}' a ({r.x:.3f}, {r.y:.3f})")
        print(f"\n  Suggerimento: riavvia con il nome corretto:")
        print(f"  python3 calibrate.py <tuo_nome_utente>")
        return 1

    # Step 5: Parse table state
    print("\n[5] Analisi tavolo...")
    reader = TableReader(hero_name=hero_name)
    state = reader.read(image)

    print(f"\n  --- STATO TAVOLO ---")
    print(f"  Pot: {state.pot} BB")
    print(f"  Street: {state.street.value}")
    print(f"  Hero deve agire: {'SI' if state.hero_to_act else 'No'}")
    if state.bet_to_call > 0:
        print(f"  Da chiamare: {state.bet_to_call} BB")
    if state.hero_cards:
        print(f"  Carte hero: {state.hero_cards[0]} {state.hero_cards[1]}")
    else:
        print(f"  Carte hero: non rilevate (card reader da calibrare)")
    if state.board:
        print(f"  Board: {' '.join(str(c) for c in state.board)}")

    print(f"\n  --- GIOCATORI ---")
    for p in state.players:
        marker = " (HERO)" if p.is_hero else ""
        print(f"  {p.name:<18} {p.stack:>7} BB   bet: {p.bet} BB{marker}")

    # Step 6: Show all detected text for debugging
    print(f"\n  --- TUTTI I TESTI OCR ---")
    for r in sorted(results, key=lambda r: r.y):
        label = ""
        if _fuzzy_match(r.text, hero_name):
            label = " ← HERO"
        elif "piatto" in r.text.lower():
            label = " ← POT"
        elif "fold" in r.text.lower() or "chiama" in r.text.lower():
            label = " ← AZIONE"
        elif _is_amount(r.text) and r.y < 0.85:
            label = " ← IMPORTO"
        elif _is_player_name(r.text) and 0.10 < r.y < 0.85:
            label = " ← GIOCATORE?"

        print(f"  ({r.x:.2f}, {r.y:.2f}) [{r.confidence:.1f}] \"{r.text}\"{label}")

    print(f"\n{'=' * 60}")
    print(f"  Calibrazione completata!")
    print(f"  Se i dati sono corretti, avvia: python3 run.py")
    print(f"  Screenshot salvato: {save_path}")
    print(f"{'=' * 60}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
