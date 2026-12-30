"""Draw digits in the typefaces of a folder."""
from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

LIGHT, REGULAR, BOLD = 300, 400, 700


def load_fonts(folder: Path, size: int) -> list[ImageFont.FreeTypeFont]:
    """Every font in the folder, and a variable one in three weights."""
    fonts = []
    for path in sorted(folder.glob("*.ttf")):
        font = ImageFont.truetype(str(path), size)
        try:
            axes = font.get_variation_axes()
        except OSError:  # not a variable font
            fonts.append(font)
            continue
        for weight in (LIGHT, REGULAR, BOLD):
            font = ImageFont.truetype(str(path), size)
            font.set_variation_by_axes([
                min(max(weight, axis["minimum"]), axis["maximum"]) if _is_weight(axis) else axis["default"]
                for axis in axes
            ])
            fonts.append(font)
    return fonts


def _is_weight(axis: dict) -> bool:
    return axis["name"] in (b"Weight", "Weight")


def draw_digits(fonts: list[ImageFont.FreeTypeFont]) -> tuple[np.ndarray, np.ndarray]:
    """Draw 1 to 9 in every font, white on black and as large in the frame as in MNIST."""
    images, digits = [], []
    for font in fonts:
        for digit in range(1, 10):
            canvas = Image.new("L", (200, 200))
            ImageDraw.Draw(canvas).text((100, 100), str(digit), font=font, fill=255, anchor="mm")
            left, top, right, bottom = canvas.getbbox()
            glyph = np.array(canvas)[top:bottom, left:right]
            scale = 40 / max(glyph.shape)
            glyph = cv2.resize(glyph, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
            height, width = glyph.shape
            image = np.zeros((56, 56), np.uint8)
            y, x = (56 - height) // 2, (56 - width) // 2
            image[y: y + height, x: x + width] = glyph
            images.append(image)
            digits.append(digit)
    return np.array(images), np.array(digits)
