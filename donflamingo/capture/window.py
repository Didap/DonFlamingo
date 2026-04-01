"""Capture the PokerStars window on macOS, isolated from overlapping windows."""

import subprocess
import tempfile
import os
from dataclasses import dataclass
from typing import Optional, Tuple, List

from PIL import Image
from Quartz import (
    CGWindowListCopyWindowInfo,
    kCGWindowListOptionOnScreenOnly,
    kCGNullWindowID,
)

from donflamingo.config import POKERSTARS_APP_NAME


@dataclass
class WindowInfo:
    window_id: int
    title: str
    x: int
    y: int
    width: int
    height: int
    owner_name: str


def find_pokerstars_windows() -> list[WindowInfo]:
    """Find all PokerStars table windows.

    Returns list of WindowInfo for each PokerStars table window found.
    Table windows have titles containing "Hold'em", "Omaha", or "Stud".
    Falls back to all PokerStars windows if no table windows found.
    """
    window_list = CGWindowListCopyWindowInfo(
        kCGWindowListOptionOnScreenOnly, kCGNullWindowID
    )

    TABLE_KEYWORDS = ("hold'em", "holdem", "omaha", "stud", "no limit", "pot limit")

    all_ps = []
    table_windows = []
    for window in window_list:
        owner = window.get("kCGWindowOwnerName", "")
        if POKERSTARS_APP_NAME.lower() not in owner.lower():
            continue

        bounds = window.get("kCGWindowBounds", {})
        w = int(bounds.get("Width", 0))
        h = int(bounds.get("Height", 0))

        # Skip tiny windows (menus, tooltips, shadows)
        if w < 400 or h < 300:
            continue

        title = window.get("kCGWindowName", "") or owner
        info = WindowInfo(
            window_id=int(window.get("kCGWindowNumber", 0)),
            title=title,
            x=int(bounds.get("X", 0)),
            y=int(bounds.get("Y", 0)),
            width=w,
            height=h,
            owner_name=owner,
        )
        all_ps.append(info)

        # Prefer windows with table-game keywords in title
        if any(kw in title.lower() for kw in TABLE_KEYWORDS):
            table_windows.append(info)

    return table_windows if table_windows else all_ps


def find_pokerstars_window() -> Optional[WindowInfo]:
    """Find the main PokerStars table window (largest one)."""
    windows = find_pokerstars_windows()
    if not windows:
        return None
    # Return the largest window (most likely the table)
    return max(windows, key=lambda w: w.width * w.height)


def capture_window(window_id: int) -> Image.Image:
    """Capture a specific window by ID, isolated from overlapping windows.

    Uses macOS `screencapture -l` which captures the window content
    even when obscured by other windows.
    """
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
        tmp_path = tmp.name

    try:
        subprocess.check_output(
            ["screencapture", "-l", str(window_id), "-o", "-x", tmp_path],
            stderr=subprocess.PIPE,
        )
        image = Image.open(tmp_path).copy()
        return image
    finally:
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)


def capture_pokerstars() -> Optional[Tuple[WindowInfo, Image.Image]]:
    """Find and capture the PokerStars table window.

    Returns (window_info, image) or None if not found.
    """
    window = find_pokerstars_window()
    if window is None:
        return None

    image = capture_window(window.window_id)
    return window, image
