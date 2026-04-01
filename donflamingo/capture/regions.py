"""Region definitions for PokerStars 6-max table layout.

All regions are defined as proportional coordinates (x%, y%, w%, h%)
relative to the window size. This makes them resolution-independent.

These values need calibration against real PokerStars screenshots.
The layout assumes the standard PokerStars desktop client on macOS.
"""

from dataclasses import dataclass


@dataclass
class Region:
    """A rectangular region defined as proportions of window size."""
    x: float  # left edge (0.0 - 1.0)
    y: float  # top edge (0.0 - 1.0)
    w: float  # width (0.0 - 1.0)
    h: float  # height (0.0 - 1.0)

    def to_pixels(self, img_width: int, img_height: int) -> tuple[int, int, int, int]:
        """Convert to pixel coordinates (left, top, right, bottom) for PIL crop."""
        left = int(self.x * img_width)
        top = int(self.y * img_height)
        right = int((self.x + self.w) * img_width)
        bottom = int((self.y + self.h) * img_height)
        return left, top, right, bottom


@dataclass
class SeatRegions:
    """Regions for a single player seat."""
    name: Region
    stack: Region
    bet: Region
    cards: Region  # area where player's cards appear


# PokerStars 6-max table layout (proportional coordinates)
# Seat positions clockwise from bottom-center (hero):
#
#       [Seat 3]          [Seat 4]
#   [Seat 2]                  [Seat 5]
#       [Seat 1]          [Seat 6]
#              [HERO / Seat 0]
#
# NOTE: These are initial estimates. They MUST be calibrated
# against a real PokerStars screenshot. The calibrate() function
# can help with this.

POT_REGION = Region(0.38, 0.30, 0.24, 0.05)

# Community cards (5 cards in a row, center of table)
BOARD_REGION = Region(0.28, 0.36, 0.44, 0.12)

# Individual board card slots (within BOARD_REGION)
BOARD_CARD_REGIONS = [
    Region(0.30, 0.36, 0.07, 0.12),   # card 1
    Region(0.38, 0.36, 0.07, 0.12),   # card 2
    Region(0.46, 0.36, 0.07, 0.12),   # card 3
    Region(0.54, 0.36, 0.07, 0.12),   # card 4 (turn)
    Region(0.62, 0.36, 0.07, 0.12),   # card 5 (river)
]

# Hero's hole cards (bottom center)
HERO_CARD_REGIONS = [
    Region(0.42, 0.72, 0.06, 0.10),   # hero card 1
    Region(0.50, 0.72, 0.06, 0.10),   # hero card 2
]

# Action buttons area (Fold / Check-Call / Raise)
ACTION_BUTTONS_REGION = Region(0.55, 0.88, 0.42, 0.08)

# Dealer button region (will be near one of the seats)
DEALER_BUTTON_REGION = Region(0.20, 0.20, 0.60, 0.60)

# 6-max seat layout
# Each seat has: name, stack, bet area, cards area
SEAT_REGIONS = {
    # Bottom center (hero position)
    0: SeatRegions(
        name=Region(0.42, 0.84, 0.16, 0.03),
        stack=Region(0.42, 0.87, 0.16, 0.03),
        bet=Region(0.42, 0.62, 0.16, 0.04),
        cards=Region(0.42, 0.72, 0.16, 0.10),
    ),
    # Bottom left
    1: SeatRegions(
        name=Region(0.08, 0.62, 0.16, 0.03),
        stack=Region(0.08, 0.65, 0.16, 0.03),
        bet=Region(0.24, 0.52, 0.12, 0.04),
        cards=Region(0.10, 0.52, 0.12, 0.08),
    ),
    # Top left
    2: SeatRegions(
        name=Region(0.08, 0.22, 0.16, 0.03),
        stack=Region(0.08, 0.25, 0.16, 0.03),
        bet=Region(0.24, 0.30, 0.12, 0.04),
        cards=Region(0.10, 0.14, 0.12, 0.08),
    ),
    # Top center-left
    3: SeatRegions(
        name=Region(0.32, 0.06, 0.16, 0.03),
        stack=Region(0.32, 0.09, 0.16, 0.03),
        bet=Region(0.35, 0.24, 0.12, 0.04),
        cards=Region(0.35, 0.00, 0.12, 0.08),
    ),
    # Top center-right
    4: SeatRegions(
        name=Region(0.54, 0.06, 0.16, 0.03),
        stack=Region(0.54, 0.09, 0.16, 0.03),
        bet=Region(0.54, 0.24, 0.12, 0.04),
        cards=Region(0.56, 0.00, 0.12, 0.08),
    ),
    # Bottom right
    5: SeatRegions(
        name=Region(0.76, 0.62, 0.16, 0.03),
        stack=Region(0.76, 0.65, 0.16, 0.03),
        bet=Region(0.64, 0.52, 0.12, 0.04),
        cards=Region(0.78, 0.52, 0.12, 0.08),
    ),
}


def get_all_text_regions() -> dict[str, Region]:
    """Get all regions that contain text for OCR scanning."""
    regions = {
        "pot": POT_REGION,
        "action_buttons": ACTION_BUTTONS_REGION,
    }
    for seat_idx, seat in SEAT_REGIONS.items():
        regions[f"seat_{seat_idx}_name"] = seat.name
        regions[f"seat_{seat_idx}_stack"] = seat.stack
        regions[f"seat_{seat_idx}_bet"] = seat.bet
    return regions
