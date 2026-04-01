#!/usr/bin/env python3
"""Create card rank templates from a PokerStars screenshot.

Run this while sitting at a table with cards visible.
It finds card rectangles, crops the rank corner, and asks you to label each one.

Usage:
    python3 create_templates.py [hero_name]

Templates are saved to donflamingo/capture/templates/rank_X.png
Run multiple times across hands to collect all 13 ranks.
"""

import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

import cv2
import numpy as np
from PIL import Image

from donflamingo.capture.window import find_pokerstars_windows, capture_window
from donflamingo.capture.table_reader import TableReader
from donflamingo.config import HERO_NAME

TEMPLATE_DIR = os.path.join(os.path.dirname(__file__), "donflamingo", "capture", "templates")
TEMPLATE_SIZE = (100, 140)  # width, height — large for accurate matching — normalized size for all templates
VALID_RANKS = {"A", "K", "Q", "J", "T", "9", "8", "7", "6", "5", "4", "3", "2"}


def find_card_boxes(region_img: np.ndarray, max_cards: int = 7):
    """Find white card rectangles in a region."""
    gray = cv2.cvtColor(region_img, cv2.COLOR_RGB2GRAY)
    h, w = gray.shape

    white_mask = (gray > 150).astype(np.float32)
    col_white = white_mask.mean(axis=0)
    is_card_col = col_white > 0.15

    groups = []
    in_group = False
    start = 0
    for i in range(w):
        if is_card_col[i] and not in_group:
            in_group = True
            start = i
        elif not is_card_col[i] and in_group:
            in_group = False
            groups.append((start, i - 1))
    if in_group:
        groups.append((start, w - 1))

    min_card_w = max(10, int(w * 0.03))
    groups = [(s, e) for s, e in groups if (e - s + 1) >= min_card_w]

    boxes = []
    for s, e in groups:
        strip = gray[:, s:e+1]
        # Find card top: where avg brightness crosses from dark (felt) to light (card)
        col_mean = strip.mean(axis=1)
        card_rows = np.where(col_mean > 120)[0]
        if len(card_rows) < 5:
            continue
        y0 = int(card_rows[0])
        bright_rows = np.where(col_mean > 150)[0]
        y1 = int(bright_rows[-1]) + 1
        cw = e - s + 1
        ch = y1 - y0
        if ch < cw * 0.3 or cw < 15 or ch < 15:
            continue
        boxes.append((s, y0, e + 1, y1))

    # Split boxes that are too wide (two cards merged)
    # A single card is roughly 5-10% of region width
    max_single_card_w = max(int(w * 0.12), 60)
    split_boxes = []
    for x0, y0, x1, y1 in boxes:
        bw = x1 - x0
        if bw > max_single_card_w * 1.5:
            # Find the darkest column in the middle to split
            strip = gray[y0:y1, x0:x1]
            col_brightness = strip.mean(axis=0)
            mid_start = int(bw * 0.3)
            mid_end = int(bw * 0.7)
            if mid_end > mid_start:
                mid_col = mid_start + int(np.argmin(col_brightness[mid_start:mid_end]))
                split_boxes.append((x0, y0, x0 + mid_col, y1))
                split_boxes.append((x0 + mid_col, y0, x1, y1))
                continue
        split_boxes.append((x0, y0, x1, y1))
    boxes = split_boxes

    # Merge overlapping
    if len(boxes) > 1:
        boxes.sort(key=lambda b: b[0])
        merged = [boxes[0]]
        for box in boxes[1:]:
            prev = merged[-1]
            if box[0] < prev[2] + 3:
                merged[-1] = (prev[0], min(prev[1], box[1]), max(prev[2], box[2]), max(prev[3], box[3]))
            else:
                merged.append(box)
        boxes = merged

    return boxes[:max_cards]


def extract_rank_corner(card_img: np.ndarray) -> np.ndarray:
    """Extract and normalize the rank corner of a card."""
    h, w = card_img.shape[:2]
    # Top-left corner: 40% height, 55% width (where the rank character is)
    corner = card_img[:int(h * 0.40), :int(w * 0.55)]
    # Convert to grayscale → binary (color-independent: any suit becomes black on white)
    gray = cv2.cvtColor(corner, cv2.COLOR_RGB2GRAY)
    _, binary = cv2.threshold(gray, 160, 255, cv2.THRESH_BINARY)
    resized = cv2.resize(binary, TEMPLATE_SIZE, interpolation=cv2.INTER_AREA)
    _, resized = cv2.threshold(resized, 128, 255, cv2.THRESH_BINARY)
    return resized


def main():
    hero_name = sys.argv[1] if len(sys.argv) > 1 else HERO_NAME

    os.makedirs(TEMPLATE_DIR, exist_ok=True)

    # Check existing templates
    existing = set()
    for f in os.listdir(TEMPLATE_DIR):
        if f.startswith("rank_") and f.endswith(".png"):
            rank = f[5:-4]  # "rank_A.png" → "A"
            existing.add(rank)
    if existing:
        print(f"Template esistenti: {', '.join(sorted(existing))}")
        missing = VALID_RANKS - existing
        if missing:
            print(f"Mancanti: {', '.join(sorted(missing))}")
        else:
            print("Tutti i 13 template presenti!")
            resp = input("Vuoi sovrascriverli? (s/n): ").strip().lower()
            if resp != "s":
                return 0

    print("\n" + "=" * 60)
    print("  Calibrazione Template Carte")
    print("=" * 60)
    print("\nAssicurati di avere carte visibili sul tavolo.")
    print("Premi INVIO per catturare...")
    input()

    windows = find_pokerstars_windows()
    if not windows:
        print("ERRORE: PokerStars non trovato!")
        return 1

    window = max(windows, key=lambda w: w.width * w.height)
    image = capture_window(window.window_id)
    img_w, img_h = image.size
    print(f"Screenshot: {img_w}x{img_h}")
    image.save("/tmp/df_templates_full.png")

    reader = TableReader(hero_name=hero_name)
    state = reader.read(image)
    print(f"Hero pos: {reader._hero_pos}")

    arr = np.array(image)
    all_cards = []

    # Scan board region
    board_region = reader._get_board_region()
    box = board_region.to_pixels(img_w, img_h)
    board_crop = arr[box[1]:box[3], box[0]:box[2]]
    board_boxes = find_card_boxes(board_crop)
    print(f"\nBoard: {len(board_boxes)} carte trovate")
    for bx in board_boxes:
        card = board_crop[bx[1]:bx[3], bx[0]:bx[2]]
        all_cards.append(("board", card))

    # Scan hero region
    hero_region = reader._get_hero_region()
    box = hero_region.to_pixels(img_w, img_h)
    hero_crop = arr[box[1]:box[3], box[0]:box[2]]
    hero_boxes = find_card_boxes(hero_crop, max_cards=2)
    print(f"Hero: {len(hero_boxes)} carte trovate")
    for bx in hero_boxes:
        card = hero_crop[bx[1]:bx[3], bx[0]:bx[2]]
        all_cards.append(("hero", card))

    if not all_cards:
        print("\nNessuna carta trovata! Assicurati che ci siano carte visibili.")
        return 1

    print(f"\nTotale: {len(all_cards)} carte da etichettare")
    print("Per ogni carta, inserisci il rank (A/K/Q/J/T/9/8/7/6/5/4/3/2)")
    print("Premi INVIO per saltare, 'q' per uscire\n")

    saved = 0
    for i, (source, card_img) in enumerate(all_cards):
        # Save card image for reference
        card_path = f"/tmp/df_template_card_{i+1}.png"
        # Save a big version for the user to see
        big = cv2.resize(card_img, (card_img.shape[1]*4, card_img.shape[0]*4), interpolation=cv2.INTER_NEAREST)
        cv2.imwrite(card_path, cv2.cvtColor(big, cv2.COLOR_RGB2BGR))

        # Extract rank corner
        corner = extract_rank_corner(card_img)
        corner_path = f"/tmp/df_template_corner_{i+1}.png"
        big_corner = cv2.resize(corner, (corner.shape[1]*6, corner.shape[0]*6), interpolation=cv2.INTER_NEAREST)
        cv2.imwrite(corner_path, big_corner)

        print(f"  Carta {i+1}/{len(all_cards)} ({source}): {card_img.shape[1]}x{card_img.shape[0]}px")
        print(f"    Immagine: {card_path}")
        print(f"    Corner:   {corner_path}")

        # Open the card image for the user
        os.system(f"open {card_path}")

        rank = input(f"    Rank? ").strip().upper()
        if rank == "Q" and len(rank) == 1:
            pass  # Q is valid
        if rank == "Q!":
            break
        if not rank:
            print("    Saltata")
            continue
        if rank not in VALID_RANKS:
            print(f"    '{rank}' non valido, saltata")
            continue

        # Save template
        template_path = os.path.join(TEMPLATE_DIR, f"rank_{rank}.png")
        cv2.imwrite(template_path, corner)
        print(f"    Salvato: {template_path}")
        saved += 1

    # Summary
    print(f"\n{'=' * 60}")
    print(f"  Template salvati: {saved}")
    existing_after = set()
    for f in os.listdir(TEMPLATE_DIR):
        if f.startswith("rank_") and f.endswith(".png"):
            existing_after.add(f[5:-4])
    missing = VALID_RANKS - existing_after
    print(f"  Template presenti: {', '.join(sorted(existing_after))}")
    if missing:
        print(f"  Mancanti: {', '.join(sorted(missing))}")
        print(f"\n  Gioca altre mani e riesegui per raccogliere i mancanti!")
    else:
        print(f"\n  Tutti i 13 template raccolti!")
    print(f"{'=' * 60}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
