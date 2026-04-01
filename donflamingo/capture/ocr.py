"""OCR using Apple Vision Framework via ocrmac."""

import re
from dataclasses import dataclass
from typing import Optional, List

from PIL import Image

from donflamingo.capture.regions import Region


@dataclass
class OCRResult:
    text: str
    confidence: float
    x: float  # center x, normalized 0-1 (0=left, 1=right)
    y: float  # center y, normalized 0-1 (0=top, 1=bottom)
    w: float  # width, normalized
    h: float  # height, normalized


def ocr_image(image: Image.Image) -> List[OCRResult]:
    """Run OCR on an entire image. Returns list of recognized text with positions."""
    from ocrmac.ocrmac import OCR as _OCR

    results = _OCR(image, language_preference=["en-US", "it-IT"]).recognize()
    parsed = []
    for item in results:
        text = item[0]
        confidence = item[1]
        bbox = item[2]
        # ocrmac bbox: [x_center, y_center_bottom_up, width, height]
        # Vision framework has Y=0 at bottom, Y=1 at top
        # Convert to Y=0 at top, Y=1 at bottom
        x_center = bbox[0]
        y_center = 1.0 - bbox[1]  # flip Y
        w = bbox[2]
        h = bbox[3]
        parsed.append(OCRResult(
            text=text,
            confidence=confidence,
            x=x_center,
            y=y_center,
            w=w,
            h=h,
        ))
    return parsed


def ocr_region(image: Image.Image, region: Region) -> List[OCRResult]:
    """Run OCR on a specific region of the image."""
    img_w, img_h = image.size
    box = region.to_pixels(img_w, img_h)
    box = (max(0, box[0]), max(0, box[1]), min(img_w, box[2]), min(img_h, box[3]))
    if box[2] <= box[0] or box[3] <= box[1]:
        return []
    cropped = image.crop(box)
    if cropped.size[0] < 5 or cropped.size[1] < 5:
        return []
    return ocr_image(cropped)


def parse_amount(text: str) -> Optional[float]:
    """Parse an amount from OCR text. Handles both € and BB formats.

    Examples: '€10.50', '€0,05', '34,5 BB', '12 BB', '148 BB', '3 BB'
    """
    text = text.strip()

    # BB format: "34,5 BB", "12 BB"
    bb_match = re.search(r"([\d]+(?:[.,]\d+)?)\s*BB", text, re.IGNORECASE)
    if bb_match:
        amount_str = bb_match.group(1).replace(",", ".")
        try:
            return float(amount_str)
        except ValueError:
            pass

    # Euro format: "€10.50", "€0,05"
    text_clean = text.replace("€", "").strip()
    match = re.search(r"(\d+[.,]\d+)", text_clean)
    if match:
        amount_str = match.group(1).replace(",", ".")
        try:
            return float(amount_str)
        except ValueError:
            pass

    # Plain integer
    match = re.search(r"(\d+)", text_clean)
    if match:
        try:
            return float(match.group(1))
        except ValueError:
            pass

    return None


def parse_pot(text: str) -> Optional[float]:
    """Parse pot amount from text like 'Piatto: 22 BB' or 'Pot: €2.40'."""
    text = text.strip()
    pot_match = re.search(r"(?:Piatto|Pot)\s*:\s*([\d]+(?:[.,]\d+)?)\s*(BB)?", text, re.IGNORECASE)
    if pot_match:
        amount_str = pot_match.group(1).replace(",", ".")
        try:
            return float(amount_str)
        except ValueError:
            pass
    return parse_amount(text)
