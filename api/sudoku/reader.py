from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

import cv2
import numpy as np

CELL_SIZE = 40

# Relative to the typical digit in the same puzzle. In the measured photos real
# digits start at 0.13, even in deep shadow, and show-through ends at 0.09.
MIN_INK = 0.1

_MODEL = Path(__file__).parent / "digits.onnx"


class Reading(NamedTuple):
    value: int  # 0 = empty
    handwriting: float  # 0 = surely printed, 1 = surely handwritten
    confidence: float  # in the value, not in the handwriting

    @property
    def handwritten(self) -> bool:
        return self.value != 0 and self.handwriting > 0.5


def read_cells(grid: np.ndarray) -> list[Reading]:
    """Read the 81 cells of a straightened grid in row-major order."""
    cells = cut_cells(grid)
    net = _load_model()
    net.setInput(standardize(cells)[:, None])
    scores = net.forward()
    digits = _softmax(scores[:, :10])
    styles = _softmax(scores[:, 10:])
    readings = [
        Reading(int(digit.argmax()), float(style[1]), float(digit.max()))
        for digit, style in zip(digits, styles)
    ]
    return _clear_show_through(cells, readings)


def _clear_show_through(cells: np.ndarray, readings: list[Reading]) -> list[Reading]:
    """Empty the cells whose only ink shines through from the back of the page."""
    ink = _ink_strength(cells)
    filled = [strength for strength, reading in zip(ink, readings) if reading.value]
    if not filled:
        return readings
    faintest = MIN_INK * np.median(filled)
    return [
        reading if strength >= faintest else Reading(0, 0.0, 1.0)
        for strength, reading in zip(ink, readings)
    ]


def _ink_strength(cells: np.ndarray) -> np.ndarray:
    # The border is left out because it holds the grid lines
    inner = cells[:, 7:-7, 7:-7].reshape(len(cells), -1)
    return np.median(inner, axis=1) - np.percentile(inner, 4, axis=1)


def cut_cells(grid: np.ndarray) -> np.ndarray:
    # A small overlap keeps digits that touch the grid lines whole
    margin = 2
    size = grid.shape[0] // 9
    padded = cv2.copyMakeBorder(grid, margin, margin, margin, margin, cv2.BORDER_REPLICATE)
    return np.stack([
        cv2.resize(
            padded[r * size: (r + 1) * size + 2 * margin, c * size: (c + 1) * size + 2 * margin],
            (CELL_SIZE, CELL_SIZE), interpolation=cv2.INTER_AREA,
        )
        for r in range(9) for c in range(9)
    ])


def standardize(cells: np.ndarray) -> np.ndarray:
    """Remove brightness and contrast differences between photos."""
    cells = cells.astype(np.float32)
    mean = cells.mean((-1, -2), keepdims=True)
    # The constant keeps paper grain in an empty cell from being blown up into ink
    deviation = cells.std((-1, -2), keepdims=True) + 8
    return (cells - mean) / deviation


def _softmax(scores: np.ndarray) -> np.ndarray:
    exponents = np.exp(scores - scores.max(axis=1, keepdims=True))
    return exponents / exponents.sum(axis=1, keepdims=True)


@lru_cache(maxsize=1)
def _load_model() -> cv2.dnn.Net:
    return cv2.dnn.readNetFromONNX(str(_MODEL))
