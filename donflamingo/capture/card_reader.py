"""Card recognition using PokerStars' own rank/suit template images.

Templates are the actual rank and suit PNGs from the PokerStars app bundle.
Uses multi-scale template matching to handle different card sizes.
"""

import os
from typing import Optional, List, Tuple

import cv2
import numpy as np
from PIL import Image

from donflamingo.capture.models import Card, Suit, VALID_RANKS
from donflamingo.capture.regions import Region

TEMPLATE_DIR = os.path.join(os.path.dirname(__file__), "templates")
MIN_MATCH_SCORE = 0.45

# Loaded templates
_rank_templates: dict = {}  # {"A": np.ndarray, ...}
_suit_templates: dict = {}  # {Suit.HEARTS: np.ndarray, ...}

SUIT_FILE_MAP = {
    "suit_spade.png": Suit.SPADES,
    "suit_heart.png": Suit.HEARTS,
    "suit_diamond.png": Suit.DIAMONDS,
    "suit_club.png": Suit.CLUBS,
}

RANK_FILE_MAP = {
    "rank_a.png": "A", "rank_k.png": "K", "rank_q.png": "Q", "rank_j.png": "J",
    "rank_10.png": "T", "rank_9.png": "9", "rank_8.png": "8", "rank_7.png": "7",
    "rank_6.png": "6", "rank_5.png": "5", "rank_4.png": "4", "rank_3.png": "3",
    "rank_2.png": "2",
}


def _load_with_white_bg(path: str) -> Optional[np.ndarray]:
    """Load a PNG with alpha. The rank/suit shape is where alpha > 0.

    Returns binary image: white background, black where the character is.
    """
    img = cv2.imread(path, cv2.IMREAD_UNCHANGED)
    if img is None:
        return None
    if len(img.shape) > 2 and img.shape[2] == 4:
        # Use alpha channel as mask: alpha > 30 means "character pixel"
        alpha = img[:, :, 3]
        binary = np.where(alpha > 30, 0, 255).astype(np.uint8)
    else:
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if len(img.shape) > 2 else img
        _, binary = cv2.threshold(gray, 128, 255, cv2.THRESH_BINARY)
    return binary


def _load_templates():
    """Load rank and suit templates from disk (once)."""
    global _rank_templates, _suit_templates
    if _rank_templates:
        return
    if not os.path.isdir(TEMPLATE_DIR):
        return

    for fname in os.listdir(TEMPLATE_DIR):
        if not fname.endswith(".png") or "suit_" in fname:
            continue
        # Extract rank from filename: "default_rank_a.png" → "A"
        base = fname[:-4]
        rank = None
        for prefix in ("default_rank_", "large_rank_", "rank_"):
            if base.startswith(prefix):
                r = base[len(prefix):]
                if r in ("a", "k", "q", "j", "t"):
                    rank = r.upper()
                elif r == "10":
                    rank = "T"
                elif r.isdigit():
                    rank = r
                break
        if rank is None:
            continue
        img = _load_with_white_bg(os.path.join(TEMPLATE_DIR, fname))
        if img is not None:
            key = f"{rank}_{fname}"
            _rank_templates[key] = (rank, img)

    for fname, suit in SUIT_FILE_MAP.items():
        path = os.path.join(TEMPLATE_DIR, fname)
        if os.path.exists(path):
            img = _load_with_white_bg(path)
            if img is not None:
                _suit_templates[suit] = img


def _find_card_boxes(region_img: np.ndarray, max_cards: int = 5, clipped: bool = False) -> List[Tuple[int, int, int, int]]:
    """Find white card rectangles in region."""
    gray = cv2.cvtColor(region_img, cv2.COLOR_RGB2GRAY)
    h, w = gray.shape

    brightness_thresh = 150 if clipped else 185
    col_thresh = 0.12 if clipped else 0.20

    white_mask = (gray > brightness_thresh).astype(np.float32)
    col_white = white_mask.mean(axis=0)
    is_card_col = col_white > col_thresh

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
        col_mean = strip.mean(axis=1)
        top_thresh = 100 if clipped else 120
        card_rows = np.where(col_mean > top_thresh)[0]
        if len(card_rows) < 5:
            continue
        y0 = int(card_rows[0])
        bright_rows = np.where(col_mean > brightness_thresh)[0]
        if len(bright_rows) < 3:
            continue
        y1 = int(bright_rows[-1]) + 1
        cw = e - s + 1
        ch = y1 - y0
        min_h_ratio = 0.3 if clipped else 0.4
        min_w = 50 if not clipped else 60
        min_h = 50 if not clipped else 40
        if ch < cw * min_h_ratio or cw < min_w or ch < min_h:
            continue
        boxes.append((s, y0, e + 1, y1))

    # Split too-wide boxes
    max_single_card_w = max(int(w * 0.12), 60)
    split_boxes = []
    for x0, y0, x1, y1 in boxes:
        bw = x1 - x0
        if bw > max_single_card_w * 1.5:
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
                merged[-1] = (prev[0], min(prev[1], box[1]),
                              max(prev[2], box[2]), max(prev[3], box[3]))
            else:
                merged.append(box)
        boxes = merged

    return boxes[:max_cards]


def _match_rank(card_img: np.ndarray) -> Optional[str]:
    """Match rank using multi-scale template matching. Returns best rank."""
    result = _match_rank_with_scores(card_img)
    return result[0] if result else None


def _match_rank_with_scores(card_img: np.ndarray) -> Optional[Tuple[str, float, List[Tuple[str, float]]]]:
    """Match rank, return (best_rank, best_score, top5_scores) or None."""
    _load_templates()
    if not _rank_templates:
        return None

    h, w = card_img.shape[:2]
    # Small/clipped cards (hero): use full image as search area
    # Large cards (board): use top-left corner only
    if h < 150 or w < 100:
        search_area = card_img
    else:
        search_area = card_img[:int(h * 0.55), :int(w * 0.65)]
    if search_area.size == 0:
        return None

    gray = cv2.cvtColor(search_area, cv2.COLOR_RGB2GRAY)
    _, binary = cv2.threshold(gray, 180, 255, cv2.THRESH_BINARY)
    sh, sw = binary.shape

    rank_scores: dict = {}  # rank → best_score

    for key, (rank, template) in _rank_templates.items():
        th, tw = template.shape

        for scale in np.arange(1.0, 7.0, 0.5):
            new_w = int(tw * scale)
            new_h = int(th * scale)
            if new_w >= sw - 2 or new_h >= sh - 2 or new_w < 5 or new_h < 5:
                continue

            scaled_tmpl = cv2.resize(template, (new_w, new_h), interpolation=cv2.INTER_AREA)
            result = cv2.matchTemplate(binary, scaled_tmpl, cv2.TM_CCOEFF_NORMED)
            score = float(result.max())
            if rank not in rank_scores or score > rank_scores[rank]:
                rank_scores[rank] = score

    if not rank_scores:
        return None

    sorted_ranks = sorted(rank_scores.items(), key=lambda x: -x[1])
    best_rank, best_score = sorted_ranks[0]

    if best_score < MIN_MATCH_SCORE:
        return None

    return (best_rank, best_score, sorted_ranks[:5])


def _match_suit(card_img: np.ndarray) -> Suit:
    """Match suit using template matching + color analysis as fallback."""
    _load_templates()

    h, w = card_img.shape[:2]
    # Suit symbol is below the rank, in the top-left area
    search_area = card_img[int(h * 0.20):int(h * 0.55), :int(w * 0.45)]
    if search_area.size == 0:
        return Suit.SPADES

    gray = cv2.cvtColor(search_area, cv2.COLOR_RGB2GRAY)
    _, binary = cv2.threshold(gray, 180, 255, cv2.THRESH_BINARY)

    best_suit = Suit.SPADES
    best_score = 0.5
    sh, sw = binary.shape

    for suit, template in _suit_templates.items():
        th, tw = template.shape
        for scale in np.arange(1.0, 7.0, 0.5):
            new_w = int(tw * scale)
            new_h = int(th * scale)
            if new_w >= sw - 2 or new_h >= sh - 2 or new_w < 5 or new_h < 5:
                continue
            scaled_tmpl = cv2.resize(template, (new_w, new_h), interpolation=cv2.INTER_AREA)
            result = cv2.matchTemplate(binary, scaled_tmpl, cv2.TM_CCOEFF_NORMED)
            score = float(result.max())
            if score > best_score:
                best_score = score
                best_suit = suit

    # Fallback: color analysis if template match is weak
    if best_score < 0.6:
        color_suit = _detect_suit_by_color(card_img)
        if color_suit is not None:
            return color_suit

    return best_suit


def _detect_suit_by_color(card_img: np.ndarray) -> Optional[Suit]:
    """Fallback suit detection by HSV color analysis."""
    h, w = card_img.shape[:2]
    region = card_img[2:h-2, 2:w-2]
    if region.size == 0:
        return None

    hsv = cv2.cvtColor(region, cv2.COLOR_RGB2HSV)
    white_mask = cv2.inRange(hsv, np.array([0, 0, 160]), np.array([180, 60, 255]))
    felt_mask = cv2.inRange(hsv, np.array([25, 20, 15]), np.array([95, 255, 180]))
    dark_mask = cv2.inRange(hsv, np.array([0, 0, 0]), np.array([180, 40, 80]))
    exclude = cv2.bitwise_or(white_mask, felt_mask)
    exclude = cv2.bitwise_or(exclude, dark_mask)
    keep = cv2.bitwise_not(exclude)

    COLOR_SUITS = {
        Suit.HEARTS: [((0, 100, 100), (10, 255, 255)), ((165, 100, 100), (180, 255, 255))],
        Suit.DIAMONDS: [((100, 100, 80), (130, 255, 255))],
        Suit.CLUBS: [((50, 80, 40), (95, 255, 200))],
    }

    best_suit = None
    best_count = 0
    for suit, ranges_list in COLOR_SUITS.items():
        total = 0
        for lo, hi in ranges_list:
            mask = cv2.inRange(hsv, np.array(lo), np.array(hi))
            mask = cv2.bitwise_and(mask, keep)
            total += int(cv2.countNonZero(mask))
        if total > best_count:
            best_count = total
            best_suit = suit

    if best_count >= 8 and best_suit is not None:
        return best_suit
    return Suit.SPADES


def read_cards_from_region(
    image: Image.Image, region: Region, max_cards: int = 5,
    clipped: bool = False, existing_cards: List[Card] = None,
) -> List[Card]:
    """Read cards from a region using PokerStars template matching.

    Args:
        existing_cards: Cards already detected (e.g., board cards when reading hero).
                       Used to avoid duplicates — a real deck has no duplicate cards.
    """
    img_w, img_h = image.size
    box = region.to_pixels(img_w, img_h)
    box = (max(0, box[0]), max(0, box[1]), min(img_w, box[2]), min(img_h, box[3]))
    if box[2] <= box[0] or box[3] <= box[1]:
        return []

    crop = image.crop(box)
    arr = np.array(crop)
    if arr.std() < 8:
        return []

    card_boxes = _find_card_boxes(arr, max_cards=max_cards, clipped=clipped)

    # Build set of already-used cards (for dedup)
    used = set()
    if existing_cards:
        for c in existing_cards:
            used.add(str(c))

    cards = []
    for x0, y0, x1, y1 in card_boxes:
        card_crop = arr[y0:y1, x0:x1]
        ch, cw = card_crop.shape[:2]
        # For board cards: crop just rank+suit corner (top-left ~60% width to capture "10")
        if not clipped and ch > 80 and cw > 60:
            rank_corner = card_crop[:int(ch * 0.55), :int(cw * 0.60)]
        else:
            rank_corner = card_crop
        result = _match_rank_with_scores(rank_corner)
        suit = _detect_suit_by_color(card_crop)

        if result is None:
            continue

        best_rank, best_score, top5 = result
        card = Card(rank=best_rank, suit=suit)

        # If this card already exists, try the next best rank
        if str(card) in used:
            for alt_rank, alt_score in top5[1:]:
                if alt_score < MIN_MATCH_SCORE:
                    break
                alt_card = Card(rank=alt_rank, suit=suit)
                if str(alt_card) not in used:
                    card = alt_card
                    break

        if str(card) not in used:
            cards.append(card)
            used.add(str(card))

    return cards


# Legacy API
def read_cards_from_ocr(image, ocr_results, region, max_cards=5):
    return read_cards_from_region(image, region, max_cards)

def read_cards(image, regions):
    all_cards = []
    for region in regions:
        all_cards.extend(read_cards_from_region(image, region, max_cards=5))
    return all_cards
