#!/usr/bin/env python3
"""Visual real-time debug: shows annotated screenshot with card regions and detections."""
import sys, os, time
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

    print("Debug visuale in tempo reale. Premi 'q' nella finestra per uscire.")
    print("Premi 's' per salvare screenshot corrente in /tmp/df_debug_live.png")

    reader = TableReader(hero_name=hero_name)

    while True:
        windows = find_pokerstars_windows()
        if not windows:
            time.sleep(1)
            continue

        window = max(windows, key=lambda w: w.width * w.height)
        image = capture_window(window.window_id)
        arr = np.array(image)
        img_w, img_h = image.size

        # Run table reader
        state = reader.read(image)

        # Convert to BGR for OpenCV
        display = cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)

        # --- Draw board region ---
        br = reader._get_board_region()
        bx = br.to_pixels(img_w, img_h)
        cv2.rectangle(display, (bx[0], bx[1]), (bx[2], bx[3]), (0, 255, 0), 2)
        cv2.putText(display, "BOARD", (bx[0], bx[1]-8), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)

        # Draw detected board cards
        board_arr = arr[bx[1]:bx[3], bx[0]:bx[2]]
        board_boxes = _find_card_boxes(board_arr, max_cards=5)
        for i, (x0, y0, x1, y1) in enumerate(board_boxes):
            # Offset to full image coords
            fx0, fy0 = bx[0]+x0, bx[1]+y0
            fx1, fy1 = bx[0]+x1, bx[1]+y1
            cv2.rectangle(display, (fx0, fy0), (fx1, fy1), (0, 255, 0), 1)
            card_crop = board_arr[y0:y1, x0:x1]
            rank = _match_rank(card_crop)
            suit = _match_suit(card_crop)
            label = f"{rank or '?'}{suit.value if suit else '?'}"
            cv2.putText(display, label, (fx0, fy0-5), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)

        # --- Draw hero card regions (fixed) ---
        hero_regions = reader._get_hero_card_regions_fixed()
        for i, hr in enumerate(hero_regions):
            hx = hr.to_pixels(img_w, img_h)
            cv2.rectangle(display, (hx[0], hx[1]), (hx[2], hx[3]), (0, 0, 255), 2)
            cv2.putText(display, f"H{i+1}", (hx[0], hx[1]-8), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)

            # What's inside?
            crop = arr[hx[1]:hx[3], hx[0]:hx[2]]
            if crop.size > 0 and crop.std() > 15:
                rank = _match_rank(crop)
                suit = _match_suit(crop)
                label = f"{rank or '?'}{suit.value if suit else '?'}"
                cv2.putText(display, label, (hx[0], hx[3]+20), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)

        # --- Draw hero wide region too (dashed) ---
        wr = reader._get_hero_region()
        wx = wr.to_pixels(img_w, img_h)
        # Dashed rectangle
        for j in range(wx[0], wx[2], 10):
            cv2.line(display, (j, wx[1]), (min(j+5, wx[2]), wx[1]), (255, 0, 255), 1)
            cv2.line(display, (j, wx[3]), (min(j+5, wx[2]), wx[3]), (255, 0, 255), 1)

        # --- Info overlay ---
        y_off = 30
        info_lines = [
            f"Hero pos: {reader._hero_pos}",
            f"Board: {state.board}",
            f"Hero: {state.hero_cards}",
            f"Pot: {state.pot:.1f} BB  Contributo: {state.contributo:.1f} BB",
        ]
        for line in info_lines:
            cv2.putText(display, line, (10, y_off), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
            y_off += 20

        # Resize for display (fit on screen)
        scale = min(1.0, 1200 / display.shape[1])
        if scale < 1:
            display = cv2.resize(display, None, fx=scale, fy=scale)

        cv2.imshow("DonFlamingo Debug", display)
        key = cv2.waitKey(500) & 0xFF
        if key == ord('q'):
            break
        elif key == ord('s'):
            cv2.imwrite("/tmp/df_debug_live.png", display)
            print("Salvato /tmp/df_debug_live.png")

    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
