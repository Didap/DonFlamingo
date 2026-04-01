"""Reads PokerStars table via full-image OCR + hero position as pivot.

Strategy:
1. Full-image OCR on the entire window screenshot
2. Find the hero username in the results → use as position pivot
3. Classify all other text elements by content and relative position
4. Card detection via card_reader for hero cards and board
"""

import re
from typing import Optional, List, Tuple

import numpy as np

from PIL import Image

from donflamingo.capture.models import TableState, PlayerState, Card, Street
from donflamingo.capture.ocr import ocr_image, OCRResult, parse_amount, parse_pot
from donflamingo.capture.card_reader import read_cards_from_region
from donflamingo.capture.regions import Region
from donflamingo.config import HERO_NAME


# Keywords to ignore when looking for player names
NOISE_WORDS = {
    "pokerstars", "piatto", "pot", "contributo", "fold", "call", "raise",
    "check", "bet", "chiama", "rilancia", "passa", "punta", "sempre",
    "chat", "mani", "note", "stat", "stat.", "info", "opzioni", "board",
    "aggiungi", "chips", "gioco", "responsabile", "run", "twice",
    "sit", "out", "prossima", "mano", "grande", "buio", "folda",
    "qualsiasi", "puntata", "le", "mie", "carte", "id", "adm",
    "partecipazione", "caupolican", "limit", "hold", "accesso",
    "effettuato", "eur", "no", "posto", "vuoto", "connessione",
    "italia", "bb", "v",
}

# Multi-word noise phrases
NOISE_PHRASES = {
    "gioco responsabile", "run it twice", "sit out", "aggiungi chips",
    "le mie carte", "chiama sempre", "posto vuoto", "pokerstars",
}

# Single-word noise that OCR picks up from the table
NOISE_EXACT = {
    "stars", "poker", "ars", "a", "v", "k", "q", "j",
    "check", "checked",
}


def _is_player_name(text: str) -> bool:
    """Check if text looks like a player name."""
    t = text.strip().lower()
    if len(t) < 3 or len(t) > 20:
        return False
    # Skip single characters or very short
    if len(t) <= 2:
        return False
    # Skip if it's a known keyword
    if t in NOISE_WORDS or t in NOISE_EXACT:
        return False
    # Skip multi-word noise phrases
    for phrase in NOISE_PHRASES:
        if phrase in t or t in phrase:
            return False
    # Skip if it's just numbers, symbols, or garbage like "56)"
    if re.match(r"^[\d.,€$%°()]+$", t):
        return False
    # Skip amounts: "€1,82", "€0,15", etc.
    if re.match(r"^€", t):
        return False
    # Skip if it contains BB (it's a stack/bet)
    if re.search(r"\d+.*bb", t, re.IGNORECASE):
        return False
    if t.endswith("bb"):
        return False
    # Skip if it matches pot/contributo format
    if "piatto" in t or "contributo" in t or "pot" in t:
        return False
    # Skip long phrases (player names are usually 1-2 words, <20 chars)
    if " " in t and len(t.split()) > 2:
        return False
    return True


def _is_amount(text: str) -> bool:
    """Check if text looks like a chip amount."""
    return bool(re.search(r"\d+(?:[.,]\d+)?\s*BB", text, re.IGNORECASE)) or \
           bool(re.search(r"€\s*\d+", text))


def _fuzzy_match(name: str, target: str) -> bool:
    """Fuzzy match player name (OCR may add spaces, change case)."""
    # Normalize: lowercase, remove spaces
    a = name.lower().replace(" ", "")
    b = target.lower().replace(" ", "")
    if len(a) < 4 or len(b) < 4:
        return a == b
    # Exact or substring (min 60% overlap)
    if a == b:
        return True
    shorter = min(len(a), len(b))
    if a in b and shorter >= len(b) * 0.6:
        return True
    if b in a and shorter >= len(a) * 0.6:
        return True
    return False


class TableReader:
    """Reads a PokerStars table screenshot using OCR + hero pivot."""

    def __init__(self, hero_name: str = HERO_NAME):
        self.hero_name = hero_name
        self._hero_pos: Optional[Tuple[float, float]] = None
        self._hero_pos_cached: Optional[Tuple[float, float]] = None

    def read(self, image: Image.Image) -> TableState:
        """Parse a screenshot into a TableState."""
        state = TableState()
        img_w, img_h = image.size

        # Step 1: Full-image OCR
        all_text = ocr_image(image)
        if not all_text:
            return state

        # Step 2: Find hero position (pivot)
        hero_ocr = self._find_hero(all_text)
        if hero_ocr:
            self._hero_pos = (hero_ocr.x, hero_ocr.y)
            self._hero_pos_cached = self._hero_pos
        elif self._hero_pos_cached:
            # Hero name hidden by overlay (Fold/Chiama), use cached position
            self._hero_pos = self._hero_pos_cached

        # Step 3: Extract pot and contributo
        state.pot = self._extract_pot(all_text)
        state.contributo = self._extract_contributo(all_text)

        # Step 4: Extract players (names + stacks)
        state.players = self._extract_players(all_text, hero_ocr)

        # If hero not in player list but we have cached position,
        # try to find their stack near the cached position
        if not any(p.is_hero for p in state.players) and self._hero_pos_cached:
            hero_stack = self._find_hero_stack(all_text)
            if hero_stack is not None:
                state.players.append(PlayerState(
                    name=self.hero_name,
                    stack=hero_stack,
                    seat=len(state.players),
                    is_hero=True,
                    has_cards=state.hero_cards is not None,
                ))

        # Step 5: Detect street from board cards (template matching, with dedup)
        board_region = self._get_board_region()
        state.board = read_cards_from_region(image, board_region, max_cards=5)
        state.street = state.get_street_from_board()

        # Step 6: Read hero cards — use 2 fixed regions per card
        hero_card_regions = self._get_hero_card_regions_fixed()
        if hero_card_regions:
            from donflamingo.capture.card_reader import _match_rank, _match_suit, _detect_suit_by_color
            hero_cards = []
            used = set(str(c) for c in state.board)
            for region in hero_card_regions:
                box = region.to_pixels(img_w, img_h)
                box = (max(0, box[0]), max(0, box[1]), min(img_w, box[2]), min(img_h, box[3]))
                if box[2] <= box[0] or box[3] <= box[1]:
                    continue
                card_crop = np.array(image.crop(box))
                if card_crop.std() < 15:
                    continue
                rank = _match_rank(card_crop)
                suit = _detect_suit_by_color(card_crop)
                if rank is not None:
                    card = Card(rank=rank, suit=suit)
                    if str(card) not in used:
                        hero_cards.append(card)
                        used.add(str(card))
            if len(hero_cards) >= 2:
                state.hero_cards = (hero_cards[0], hero_cards[1])

        # Step 7: Detect action buttons → hero's turn
        action_info = self._extract_action_buttons(all_text)
        state.hero_to_act = action_info["hero_to_act"]
        state.bet_to_call = action_info["bet_to_call"]

        return state

    def _find_hero(self, results: List[OCRResult]) -> Optional[OCRResult]:
        """Find the hero's username in OCR results."""
        for r in results:
            if _fuzzy_match(r.text, self.hero_name):
                return r
        return None

    def _extract_pot(self, results: List[OCRResult]) -> float:
        """Extract pot size from 'Piatto: X BB' or similar."""
        for r in results:
            if "piatto" in r.text.lower() or "pot" in r.text.lower():
                amount = parse_pot(r.text)
                if amount is not None:
                    return amount
        return 0.0

    def _extract_contributo(self, results: List[OCRResult]) -> float:
        """Extract 'Contributo: X BB' — how much the hero has put in."""
        for r in results:
            text_lower = r.text.lower()
            if "contributo" in text_lower or "contributed" in text_lower:
                amount = parse_amount(r.text)
                if amount is not None:
                    return amount
                # Try parsing after the colon: "Contributo: 1 BB"
                match = re.search(r"[\d]+(?:[.,]\d+)?", r.text)
                if match:
                    try:
                        return float(match.group().replace(",", "."))
                    except ValueError:
                        pass
        return 0.0

    def _extract_players(
        self, results: List[OCRResult], hero_ocr: Optional[OCRResult]
    ) -> List[PlayerState]:
        """Extract player names and stacks from OCR results.

        Strategy: find texts that look like player names, then find
        the nearest "X BB" text below each name → that's their stack.
        """
        # Collect candidate names
        name_results = []
        for r in results:
            if _is_player_name(r.text) and r.confidence >= 0.3:
                # Skip texts in bottom 15% (tabs, hand history)
                if r.y > 0.85:
                    continue
                # Skip texts in top 10% (title, toolbar)
                if r.y < 0.10:
                    continue
                name_results.append(r)

        # Collect candidate amounts
        amount_results = []
        for r in results:
            if _is_amount(r.text):
                amount_results.append(r)

        # Match each name with nearest stack below it
        players = []
        used_amounts = set()

        for i, name_r in enumerate(name_results):
            name = name_r.text.strip()
            is_hero = _fuzzy_match(name, self.hero_name) if self.hero_name else False

            # Find nearest amount below and close horizontally
            best_stack = 0.0
            best_dist = float("inf")
            best_idx = -1

            for j, amt_r in enumerate(amount_results):
                if j in used_amounts:
                    continue
                # Must be below the name (y larger) and close horizontally
                dy = amt_r.y - name_r.y
                dx = abs(amt_r.x - name_r.x)
                if 0 < dy < 0.08 and dx < 0.10:
                    dist = dy + dx
                    if dist < best_dist:
                        best_dist = dist
                        amount = parse_amount(amt_r.text)
                        if amount is not None:
                            best_stack = amount
                            best_idx = j

            if best_idx >= 0:
                used_amounts.add(best_idx)

            # Find bet amount (near the player but toward center of table)
            bet = 0.0
            for j, amt_r in enumerate(amount_results):
                if j in used_amounts:
                    continue
                # Bet chips are between the player and the center
                dx = abs(amt_r.x - name_r.x)
                dy_to_name = abs(amt_r.y - name_r.y)
                # Bets are typically 0.05-0.20 away from the player name
                # and closer to center (y closer to 0.4)
                if dx < 0.20 and 0.02 < dy_to_name < 0.25:
                    center_dist = abs(amt_r.y - 0.40)
                    player_dist = abs(name_r.y - 0.40)
                    # Bet should be closer to center than the player
                    if center_dist < player_dist:
                        amount = parse_amount(amt_r.text)
                        if amount is not None and amount < best_stack:
                            bet = amount
                            used_amounts.add(j)
                            break

            players.append(PlayerState(
                name=name,
                stack=best_stack,
                seat=i,
                bet=bet,
                is_hero=is_hero,
                has_cards=True,  # assume yes, detect fold later
            ))

        return players

    def _extract_action_buttons(self, results: List[OCRResult]) -> dict:
        """Detect action buttons at the bottom of the screen."""
        info = {"hero_to_act": False, "bet_to_call": 0.0}

        for r in results:
            text_lower = r.text.lower()
            # Action buttons are at the very bottom (y > 0.90)
            if r.y < 0.88:
                continue

            if "fold" in text_lower or "chiama" in text_lower or \
               "raise" in text_lower or "rilancia" in text_lower or \
               "check" in text_lower or "passa" in text_lower or \
               "punta" in text_lower:
                info["hero_to_act"] = True

            # Extract call amount: "Chiama 10 BB" or "Call €1.00"
            call_match = re.search(
                r"(?:chiama|call)\s+([\d]+(?:[.,]\d+)?)\s*(?:BB)?",
                r.text, re.IGNORECASE
            )
            if call_match:
                try:
                    info["bet_to_call"] = float(
                        call_match.group(1).replace(",", ".")
                    )
                except ValueError:
                    pass

        return info

    def _find_hero_stack(self, results: List[OCRResult]) -> Optional[float]:
        """Find hero's stack near the cached hero position."""
        if not self._hero_pos_cached:
            return None
        hx, hy = self._hero_pos_cached
        best_amount = None
        best_dist = float("inf")
        for r in results:
            amount = parse_amount(r.text)
            if amount is None:
                continue
            # Look for amounts just below the cached hero position
            dy = r.y - hy
            dx = abs(r.x - hx)
            if 0 < dy < 0.08 and dx < 0.10:
                dist = dy + dx
                if dist < best_dist:
                    best_dist = dist
                    best_amount = amount
        return best_amount

    def _get_board_region(self) -> Region:
        """Narrow horizontal strip covering just the rank+suit area of board cards.

        Only the top ~50% of the cards — where rank and first suit symbol are.
        This avoids chips, card artwork, and other noise below.
        """
        return Region(x=0.28, y=0.35, w=0.46, h=0.09)

    def _get_hero_region(self) -> Region:
        """Single wide region covering both hero cards."""
        if self._hero_pos:
            hx, hy = self._hero_pos
            rx = hx - 0.22
            ry = hy - 0.14
        else:
            rx = 0.28
            ry = 0.56
        return Region(x=rx, y=ry, w=0.42, h=0.14)

    def _get_hero_card_regions_fixed(self) -> List[Region]:
        """Two tight regions covering just the rank+suit corner of each hero card.

        Hero cards are directly above the name badge, clipped at bottom.
        We target just the top-left area of each card (rank + suit symbol).
        """
        if not self._hero_pos and not self._hero_pos_cached:
            return []

        hx, hy = self._hero_pos or self._hero_pos_cached
        # Tight crop: rank+suit area — wide enough for "10" (two characters)
        crop_w = 0.065
        crop_h = 0.08
        gap = 0.025  # gap between the two cards
        y = hy - 0.11  # top of visible card area

        # Card 1 (left)
        x1 = hx - crop_w - gap + 0.02
        # Card 2 (right)
        x2 = hx + gap * 0.2 + 0.005

        return [
            Region(x=x1, y=y, w=crop_w, h=crop_h),
            Region(x=x2, y=y, w=crop_w, h=crop_h),
        ]

    # Keep old methods as aliases for debug_cards.py compatibility
    def _get_board_card_regions(self) -> List[Region]:
        r = self._get_board_region()
        return [r]

    def _get_hero_card_regions(self) -> List[Region]:
        r = self._get_hero_region()
        return [r]
