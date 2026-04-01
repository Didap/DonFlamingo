#!/usr/bin/env python3
"""Verify and fix template labels. Shows each template and asks to confirm/relabel."""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))

import cv2
import numpy as np

TEMPLATE_DIR = os.path.join(os.path.dirname(__file__), "donflamingo", "capture", "templates")
VALID_RANKS = {"A", "K", "Q", "J", "T", "9", "8", "7", "6", "5", "4", "3", "2"}


def main():
    templates = {}
    for f in sorted(os.listdir(TEMPLATE_DIR)):
        if f.startswith("rank_") and f.endswith(".png"):
            rank = f[5:-4]
            path = os.path.join(TEMPLATE_DIR, f)
            templates[rank] = cv2.imread(path, cv2.IMREAD_GRAYSCALE)

    print(f"Template trovati: {len(templates)}")
    print("Per ogni template: conferma con INVIO, oppure scrivi il rank corretto.\n")

    fixes = {}
    for rank in sorted(templates.keys()):
        tmpl = templates[rank]
        # Save big version
        big = cv2.resize(tmpl, (tmpl.shape[1]*4, tmpl.shape[0]*4), interpolation=cv2.INTER_NEAREST)
        path = f"/tmp/df_verify_{rank}.png"
        cv2.imwrite(path, big)
        os.system(f"open {path}")

        answer = input(f"  Template '{rank}' — corretto? (INVIO=sì, oppure scrivi rank giusto, 'd'=elimina): ").strip().upper()
        if answer == "":
            print(f"    ✓ {rank} confermato")
        elif answer == "D":
            fixes[rank] = None  # delete
            print(f"    ✗ {rank} eliminato")
        elif answer in VALID_RANKS:
            fixes[rank] = answer
            print(f"    → {rank} rinominato in {answer}")
        else:
            print(f"    ? '{answer}' non valido, saltato")

    if not fixes:
        print("\nTutti i template corretti!")
        return 0

    print(f"\nApplico {len(fixes)} modifiche...")
    for old_rank, new_rank in fixes.items():
        old_path = os.path.join(TEMPLATE_DIR, f"rank_{old_rank}.png")
        if new_rank is None:
            os.remove(old_path)
            print(f"  Eliminato rank_{old_rank}.png")
        else:
            new_path = os.path.join(TEMPLATE_DIR, f"rank_{new_rank}.png")
            if os.path.exists(new_path) and new_rank != old_rank:
                # Swap
                tmp_path = old_path + ".tmp"
                os.rename(new_path, tmp_path)
                os.rename(old_path, new_path)
                os.rename(tmp_path, os.path.join(TEMPLATE_DIR, f"rank_{old_rank}.png"))
                print(f"  Scambiato {old_rank} ↔ {new_rank}")
            else:
                os.rename(old_path, new_path)
                print(f"  Rinominato {old_rank} → {new_rank}")

    print("Fatto!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
