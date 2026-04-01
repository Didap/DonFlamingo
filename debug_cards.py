#!/usr/bin/env python3
"""Debug: mostra cosa vede il template matching per ogni carta."""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))

import cv2
import numpy as np
from PIL import Image
from donflamingo.capture.window import find_pokerstars_windows, capture_window
from donflamingo.capture.table_reader import TableReader
from donflamingo.capture.card_reader import (
    _find_card_boxes, _match_rank, _match_suit, _load_templates,
    read_cards_from_region,
)
from donflamingo.config import HERO_NAME


def main():
    hero_name = sys.argv[1] if len(sys.argv) > 1 else HERO_NAME
    _load_templates()

    windows = find_pokerstars_windows()
    if not windows:
        print("PokerStars non trovato!"); return 1

    window = max(windows, key=lambda w: w.width * w.height)
    image = capture_window(window.window_id)
    img_w, img_h = image.size
    print(f"Screenshot: {img_w}x{img_h}")

    reader = TableReader(hero_name=hero_name)
    state = reader.read(image)
    print(f"Hero pos: {reader._hero_pos}\n")

    arr = np.array(image)

    # Board
    board_region = reader._get_board_region()
    box = board_region.to_pixels(img_w, img_h)
    board_arr = arr[box[1]:box[3], box[0]:box[2]]
    board_boxes = _find_card_boxes(board_arr, max_cards=5)
    print(f"BOARD: {len(board_boxes)} carte")
    for i, (x0, y0, x1, y1) in enumerate(board_boxes):
        card = board_arr[y0:y1, x0:x1]
        rank = _match_rank(card)
        suit = _match_suit(card)
        print(f"  Card {i+1}: {x1-x0}x{y1-y0}px → rank={rank} suit={suit}")

    # Hero
    hero_region = reader._get_hero_region()
    box = hero_region.to_pixels(img_w, img_h)
    hero_arr = arr[box[1]:box[3], box[0]:box[2]]
    hero_boxes = _find_card_boxes(hero_arr, max_cards=2, clipped=True)
    print(f"\nHERO: {len(hero_boxes)} carte")
    for i, (x0, y0, x1, y1) in enumerate(hero_boxes):
        card = hero_arr[y0:y1, x0:x1]
        rank = _match_rank(card)
        suit = _match_suit(card)
        print(f"  Card {i+1}: {x1-x0}x{y1-y0}px → rank={rank} suit={suit}")

    print(f"\nRisultato: Board={state.board} Hero={state.hero_cards}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
