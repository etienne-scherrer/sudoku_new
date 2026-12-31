from __future__ import annotations

from threading import Lock
from typing import NamedTuple

import cv2
import numpy as np

from .doubts import find_doubtful
from .grid import cut_out, find_grids, straighten
from .printed import recover_printed
from .reader import Reading, read_cells

# A sudoku needs at least 17 given digits to have a single solution, so fewer
# means the photo shows something else or the grid was cut out wrongly.
MIN_DIGITS = 17
MIN_MEAN_CONFIDENCE = 0.8
# Above this, a reading that follows the rules of sudoku ends the search
SURE_CONFIDENCE = 0.95
# When the rotation of the photo counts as known. Each reading takes most of a tenth
# of a second, so trying all rotations of all candidates would take several seconds.
UPRIGHT_SCORE = 0.9
LIKELY_SCORE = 0.8
CLEAR_LEAD = 0.1

# The digit model breaks when two threads use it, and a decoded photo can take a lot of memory.
_ONE_PHOTO_AT_A_TIME = Lock()


class SudokuImportError(RuntimeError):
    """Raised for expected, user-facing import failures (bad image, no grid found)."""


class Scan(NamedTuple):
    grid: list[list[dict]]  # readOnly marks a printed digit, uncertain a doubtful reading
    photo: bytes  # a JPEG of the grid, cut out and turned so that it matches the cells


class _Found(NamedTuple):
    readings: list[Reading]
    corners: np.ndarray
    quarter_turns: int


class Importer:
    def import_image(self, image_bytes: bytes) -> Scan:
        with _ONE_PHOTO_AT_A_TIME:
            found = self._read_best_grid(self._decode(image_bytes, cv2.IMREAD_GRAYSCALE))
            if found is None:
                raise SudokuImportError(
                    "No sudoku grid detected in this image. Try a clearer photo or screenshot."
                )
            photo = self._photo_of(found, image_bytes)
        readings = found.readings

        recovered = recover_printed(readings)
        doubtful = find_doubtful(readings, recovered)
        cells = [
            {
                "value": reading.value,
                "readOnly": reading.value != 0 and (not reading.handwritten or cell in recovered),
                "uncertain": cell in doubtful,
            }
            for cell, reading in enumerate(readings)
        ]
        return Scan([cells[start: start + 9] for start in range(0, 81, 9)], photo)

    def _photo_of(self, found: _Found, image_bytes: bytes) -> bytes:
        # In color, because that is often what tells a pen from print
        square = cut_out(self._decode(image_bytes, cv2.IMREAD_COLOR), found.corners)
        upright = np.rot90(square, found.quarter_turns)
        return cv2.imencode(".jpg", upright, [cv2.IMWRITE_JPEG_QUALITY, 80])[1].tobytes()

    def _decode(self, image_bytes: bytes, mode: int) -> np.ndarray:
        buf = np.frombuffer(image_bytes, np.uint8)
        # imdecode returns None for undecodable data but throws on an empty buffer,
        # and on more pixels than OPENCV_IO_MAX_IMAGE_PIXELS (set in the Dockerfile)
        try:
            image = cv2.imdecode(buf, mode) if buf.size else None
        except cv2.error:
            raise SudokuImportError("This image is too large to read. Try a smaller one.") from None
        if image is None:
            raise SudokuImportError("Failed to decode image")
        return image

    def _read_best_grid(self, gray: np.ndarray) -> _Found | None:
        """Read the candidates in every likely rotation and keep the most plausible reading."""
        best, best_score = None, -np.inf
        rotations = range(4)
        for corners in find_grids(gray):
            # A page can show several puzzles, and a mistake in one is no reason to read its neighbor
            if best_score >= UPRIGHT_SCORE and not _overlap(best.corners, corners):
                continue
            grid = straighten(gray, corners)
            scores = {}
            for quarter_turns in rotations:
                readings = read_cells(np.rot90(grid, quarter_turns).copy())
                if sum(reading.value != 0 for reading in readings) < MIN_DIGITS:
                    continue
                confidence = float(np.mean([reading.confidence for reading in readings]))
                repeated = _count_repeated(readings)
                # A wrongly cut or rotated grid breaks the rules far more often than a person does
                score = scores[quarter_turns] = confidence - repeated / 81
                if confidence <= MIN_MEAN_CONFIDENCE:
                    continue
                found = _Found(readings, corners, quarter_turns)
                if confidence >= SURE_CONFIDENCE and not repeated:
                    return found
                if score > best_score:
                    best, best_score = found, score
                if score >= UPRIGHT_SCORE:
                    break
            # All candidates come from the same photo, so they share one rotation
            if len(rotations) > 1 and _is_upright(scores):
                rotations = [max(scores, key=scores.get)]
        return best


def _overlap(first: np.ndarray, second: np.ndarray) -> bool:
    """Tell whether the center of one grid lies inside the other."""
    return any(
        cv2.pointPolygonTest(outline.astype(np.float32), tuple(map(float, inner.mean(axis=0))), False) >= 0
        for outline, inner in ((first, second), (second, first))
    )


def _is_upright(scores: dict[int, float]) -> bool:
    """Tell whether the best rotation is clear enough to skip the others from now on."""
    first, second = sorted([-np.inf, -np.inf, *scores.values()], reverse=True)[:2]
    return first >= UPRIGHT_SCORE or (first >= LIKELY_SCORE and first - second >= CLEAR_LEAD)


def _count_repeated(readings: list[Reading]) -> int:
    """Count the digits that appear again in their row, column or box."""
    values = np.array([reading.value for reading in readings]).reshape(9, 9)
    boxes = values.reshape(3, 3, 3, 3).swapaxes(1, 2).reshape(9, 9)
    return sum(
        np.count_nonzero(unit) - len(np.unique(unit[unit > 0]))
        for unit in (*values, *values.T, *boxes)
    )
