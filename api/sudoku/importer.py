from __future__ import annotations

from threading import Lock

import cv2
import numpy as np

from .grid import find_grids, straighten
from .printed import recover_printed
from .reader import Reading, read_cells

UNCERTAIN_BELOW = 0.8

# A sudoku needs at least 17 given digits to have a single solution, so fewer
# means the photo shows something else or the grid was cut out wrongly.
MIN_DIGITS = 17
MIN_MEAN_CONFIDENCE = 0.8
# Above this, a reading that follows the rules of sudoku ends the search
SURE_CONFIDENCE = 0.95

# The digit model breaks when two threads use it, and a decoded photo can take a lot of memory.
_ONE_PHOTO_AT_A_TIME = Lock()


class SudokuImportError(RuntimeError):
    """Raised for expected, user-facing import failures (bad image, no grid found)."""


class Importer:
    def import_image(self, image_bytes: bytes) -> list[list[dict]]:
        """Return 9x9 cells; readOnly marks a printed digit, uncertain a doubtful reading."""
        with _ONE_PHOTO_AT_A_TIME:
            readings = self._read_best_grid(self._decode(image_bytes))
        if readings is None:
            raise SudokuImportError(
                "No sudoku grid detected in this image. Try a clearer photo or screenshot."
            )

        recovered = recover_printed(readings)
        cells = [
            {
                "value": reading.value,
                "readOnly": reading.value != 0 and (not reading.handwritten or cell in recovered),
                "uncertain": reading.confidence < UNCERTAIN_BELOW or cell in recovered,
            }
            for cell, reading in enumerate(readings)
        ]
        return [cells[start: start + 9] for start in range(0, 81, 9)]

    def _decode(self, image_bytes: bytes) -> np.ndarray:
        buf = np.frombuffer(image_bytes, np.uint8)
        # imdecode returns None for undecodable data but throws on an empty buffer,
        # and on more pixels than OPENCV_IO_MAX_IMAGE_PIXELS (set in the Dockerfile)
        try:
            gray = cv2.imdecode(buf, cv2.IMREAD_GRAYSCALE) if buf.size else None
        except cv2.error:
            raise SudokuImportError("This image is too large to read. Try a smaller one.") from None
        if gray is None:
            raise SudokuImportError("Failed to decode image")
        return gray

    def _read_best_grid(self, gray: np.ndarray) -> list[Reading] | None:
        """Read the candidates in all four rotations and keep the most plausible reading."""
        best, best_score = None, -np.inf
        for corners in find_grids(gray):
            grid = straighten(gray, corners)
            for quarter_turns in range(4):
                readings = read_cells(np.rot90(grid, quarter_turns).copy())
                confidence = float(np.mean([reading.confidence for reading in readings]))
                digits = sum(reading.value != 0 for reading in readings)
                if digits < MIN_DIGITS or confidence <= MIN_MEAN_CONFIDENCE:
                    continue
                repeated = _count_repeated(readings)
                if confidence >= SURE_CONFIDENCE and not repeated:
                    return readings
                # A wrongly cut or rotated grid breaks the rules far more often than a person does
                score = confidence - repeated / 81
                if score > best_score:
                    best, best_score = readings, score
        return best


def _count_repeated(readings: list[Reading]) -> int:
    """Count the digits that appear again in their row, column or box."""
    values = np.array([reading.value for reading in readings]).reshape(9, 9)
    boxes = values.reshape(3, 3, 3, 3).swapaxes(1, 2).reshape(9, 9)
    return sum(
        np.count_nonzero(unit) - len(np.unique(unit[unit > 0]))
        for unit in (*values, *values.T, *boxes)
    )
