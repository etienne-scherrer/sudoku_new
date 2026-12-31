from __future__ import annotations

from threading import Lock
from typing import NamedTuple

import cv2
import numpy as np

from .doubts import find_doubtful
from .grid import align, cut_out, find_grids, order_corners, straighten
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
# Chosen on the training images of training/README.md
DIGIT_BONUS = 0.3

# The digit model breaks when two threads use it, and a decoded photo can take a lot of memory.
_ONE_PHOTO_AT_A_TIME = Lock()


class SudokuImportError(RuntimeError):
    """Raised for expected, user-facing import failures (bad image, no grid found)."""


class GridNotFoundError(SudokuImportError):
    """Raised when a person has to show where the grid is."""


Point = tuple[float, float]  # shares of the width and the height of the photo


class Scan(NamedTuple):
    grid: list[list[dict]]  # readOnly marks a printed digit, uncertain a doubtful reading
    photo: bytes  # a JPEG of the grid, cut out and turned so that it matches the cells
    corners: list[Point]  # where the grid is in the uploaded photo, clockwise from the top left


class _Found(NamedTuple):
    readings: list[Reading]
    corners: np.ndarray
    quarter_turns: int


class Importer:
    def import_image(self, image_bytes: bytes, corners: list[Point] | None = None) -> Scan:
        """Read the grid between the given corners, or find it if there are none."""
        with _ONE_PHOTO_AT_A_TIME:
            gray = self._decode(image_bytes, cv2.IMREAD_GRAYSCALE)
            size = np.array(gray.shape[::-1])
            if corners is None:
                found = self._read_best_grid(gray)
            else:
                found = self._read_between(gray, _checked(corners) * size)
            if found is None:
                raise GridNotFoundError("No sudoku grid found in this image.")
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
        grid = [cells[start: start + 9] for start in range(0, 81, 9)]
        return Scan(grid, photo, (found.corners / size).tolist())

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
        best, best_plausibility = None, -np.inf
        rotations = range(4)
        for corners in find_grids(gray):
            # A page can show several puzzles, and a mistake in one is no reason to read its neighbor
            if best and _score(best.readings) >= UPRIGHT_SCORE and not _overlap(best.corners, corners):
                continue
            grid = straighten(gray, corners)
            scores = {}
            # With too few digits in any rotation, the cutout is hardly a sudoku and tells nothing about the photo
            decides_rotation = len(rotations) > 1
            for quarter_turns in rotations:
                readings = read_cells(np.rot90(grid, quarter_turns).copy())
                if _has_too_few_digits(readings):
                    decides_rotation = False
                    continue
                confidence = _confidence(readings)
                score = scores[quarter_turns] = _score(readings)
                if confidence <= MIN_MEAN_CONFIDENCE:
                    continue
                found = _Found(readings, corners, quarter_turns)
                if confidence >= SURE_CONFIDENCE and not _count_repeated(readings):
                    return found
                if plausibility(readings) > best_plausibility:
                    best, best_plausibility = found, plausibility(readings)
                if score >= UPRIGHT_SCORE:
                    break
            # All candidates come from the same photo, so they share one rotation
            if decides_rotation and _is_upright(scores):
                rotations = [max(scores, key=scores.get)]
        aligned = best and self._align(gray, best)
        # Digits that vanish with a better cutout were none
        return None if aligned is None or _has_too_few_digits(aligned.readings) else aligned

    def _align(self, gray: np.ndarray, found: _Found) -> _Found:
        """Read the grid once more with its corners on the lines, and keep the better reading."""
        corners = align(gray, found.corners)
        if np.abs(corners - found.corners).max() < 0.005 * max(gray.shape):
            return found
        readings = read_cells(np.rot90(straighten(gray, corners), found.quarter_turns).copy())
        aligned = _Found(readings, corners, found.quarter_turns)
        return max(found, aligned, key=lambda candidate: plausibility(candidate.readings))

    def _read_between(self, gray: np.ndarray, corners: np.ndarray) -> _Found | None:
        """Read one grid in all four rotations, however unlikely it looks: a person chose it."""
        grid = straighten(gray, corners)
        candidates = [
            _Found(read_cells(np.rot90(grid, turns).copy()), corners, turns) for turns in range(4)
        ]
        candidates = [found for found in candidates if any(reading.value for reading in found.readings)]
        return max(candidates, key=lambda found: _score(found.readings), default=None)


def _overlap(first: np.ndarray, second: np.ndarray) -> bool:
    """Tell whether the center of one grid lies inside the other."""
    return any(
        cv2.pointPolygonTest(outline.astype(np.float32), tuple(map(float, inner.mean(axis=0))), False) >= 0
        for outline, inner in ((first, second), (second, first))
    )


def _checked(corners: list[Point]) -> np.ndarray:
    ordered = order_corners(np.array(corners, np.float32))
    if len(np.unique(ordered, axis=0)) < 4 or not cv2.isContourConvex(ordered):
        raise SudokuImportError("These corners do not enclose a grid. Drag each one to a corner of the sudoku.")
    return ordered


def _has_too_few_digits(readings: list[Reading]) -> bool:
    return sum(reading.value != 0 for reading in readings) < MIN_DIGITS


def _score(readings: list[Reading]) -> float:
    # A wrongly cut or rotated grid breaks the rules far more often than a person does
    return _confidence(readings) - _count_repeated(readings) / 81


def plausibility(readings: list[Reading]) -> float:
    """Score how likely the readings come from a whole grid and not from another part of the photo."""
    # Empty cells are easy to be sure of, so confidence alone favors a cutout with few digits
    return _score(readings) + DIGIT_BONUS * sum(reading.value != 0 for reading in readings) / 81


def _confidence(readings: list[Reading]) -> float:
    return float(np.mean([reading.confidence for reading in readings]))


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
