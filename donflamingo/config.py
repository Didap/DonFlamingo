"""DonFlamingo configuration constants."""

# Screen capture
CAPTURE_INTERVAL_MS = 500
POKERSTARS_APP_NAME = "PokerStars"

# Poker
MAX_PLAYERS = 6
HERO_NAME = "riccioverde11"

# Monte Carlo equity
MONTE_CARLO_ITERATIONS = 10_000

# 4-color deck suit colors (BGR for OpenCV)
# These are approximate — calibrated from real PokerStars screenshots
SUIT_COLORS_BGR = {
    "s": (0, 0, 0),        # spades - black
    "h": (0, 0, 220),      # hearts - red
    "d": (220, 100, 0),    # diamonds - blue
    "c": (0, 160, 0),      # clubs - green
}

# Card ranks for OCR normalization
RANK_ALIASES = {
    "10": "T",
    "1O": "T",  # OCR sometimes reads 0 as O
    "lo": "T",
    "A": "A",
    "K": "K",
    "Q": "Q",
    "J": "J",
    "T": "T",
}
