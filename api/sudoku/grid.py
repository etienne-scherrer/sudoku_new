from __future__ import annotations

import cv2
import numpy as np

GRID_SIZE = 576

# Photos vary from sharp scans to dim, blurry phone shots, and no single
# threshold finds the outline in all of them. Dilating closes gaps in a faint
# outline but can merge it with nearby text, so each strength is tried.
# (block size, offset, dilation)
_MASKS = (
    (11, 2, 1), (19, 4, 1), (31, 6, 1), (51, 8, 1),
    (11, 2, 3), (19, 4, 3), (31, 6, 3), (51, 8, 3),
    (31, 3, 3), (31, 3, 5), (51, 3, 5),
)
# A subset for finding the lines and the tiles of a grid without a clear outline
_FRAMELESS_MASKS = ((11, 2), (31, 6))
_LINE_LENGTH = 40


def find_grids(gray: np.ndarray, limit: int = 8) -> list[np.ndarray]:
    """Return the corners of the most grid-like quadrilaterals, best first."""
    scale = 1000 / max(gray.shape)
    interpolation = cv2.INTER_AREA if scale < 1 else cv2.INTER_CUBIC
    small = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=interpolation)

    candidates = []
    for image in (small, 255 - small):  # dark lines, then the light ones of a dark mode
        candidates += _outlines(image) + _frameless(image)
    scored = [(_grid_score(small, corners), corners) for corners in candidates]
    scored.sort(key=lambda entry: entry[0], reverse=True)

    best: list[np.ndarray] = []
    for _, corners in scored:
        # Different thresholds find the same outline a few pixels apart
        if all(np.abs(corners - other).max() > 8 for other in best):
            best.append(corners)
        if len(best) == limit:
            break
    return [corners / scale for corners in best]


def cut_out(image: np.ndarray, corners: np.ndarray) -> np.ndarray:
    """Warp the quadrilateral to a square of GRID_SIZE pixels."""
    end = GRID_SIZE - 1
    target = np.array([[0, 0], [end, 0], [end, end], [0, end]], np.float32)
    transform = cv2.getPerspectiveTransform(corners.astype(np.float32), target)
    return cv2.warpPerspective(image, transform, (GRID_SIZE, GRID_SIZE))


def straighten(gray: np.ndarray, corners: np.ndarray) -> np.ndarray:
    """Cut the quadrilateral out as a square with dark lines on a light ground."""
    square = cut_out(gray, corners)
    # The ground covers most of the square. It is compared with the other tones and not
    # with a fixed brightness, because a dim photo is as dark as a dark mode.
    darkest, ground, lightest = _percentiles(square, 2, 50, 98)
    return 255 - square if ground < (darkest + lightest) / 2 else square


def _outlines(gray: np.ndarray) -> list[np.ndarray]:
    blurred = cv2.GaussianBlur(gray, (5, 5), 0)
    found = []
    for block_size, offset, dilation in _MASKS:
        mask = cv2.dilate(_ink(blurred, block_size, offset), np.ones((dilation, dilation), np.uint8))
        for contour in _large_contours(mask, 6):
            corners = _corners(contour)
            if corners is not None:
                found.append(corners)
    return found


def _frameless(gray: np.ndarray) -> list[np.ndarray]:
    """Find grids by their inner lines, or by their tiles if they have no lines."""
    found = []
    for block_size, offset in _FRAMELESS_MASKS:
        ink = _ink(gray, block_size, offset)
        lines = cv2.morphologyEx(ink, cv2.MORPH_OPEN, np.ones((1, _LINE_LENGTH), np.uint8))
        lines |= cv2.morphologyEx(ink, cv2.MORPH_OPEN, np.ones((_LINE_LENGTH, 1), np.uint8))
        for mask in (cv2.dilate(lines, np.ones((5, 5), np.uint8)), cv2.dilate(ink, np.ones((9, 9), np.uint8))):
            for contour in _large_contours(mask, 4):
                corners = _corners(contour)
                if corners is not None:
                    found.append(corners)
                left, top, width, height = cv2.boundingRect(contour)
                if 0.8 < width / height < 1.25:
                    right, bottom = left + width - 1, top + height - 1
                    found.append(np.array(
                        [[left, top], [right, top], [right, bottom], [left, bottom]], np.float32,
                    ))
    return found


def _ink(gray: np.ndarray, block_size: int, offset: int) -> np.ndarray:
    return cv2.adaptiveThreshold(
        gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, block_size, offset,
    )


def _large_contours(mask: np.ndarray, limit: int) -> list[np.ndarray]:
    contours, _ = cv2.findContours(mask, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    largest = sorted(contours, key=cv2.contourArea, reverse=True)[:limit]
    return [contour for contour in largest if cv2.contourArea(contour) >= mask.size * 0.06]


def _corners(contour: np.ndarray) -> np.ndarray | None:
    hull = cv2.convexHull(contour)
    perimeter = cv2.arcLength(hull, True)
    for tolerance in (0.02, 0.04, 0.06, 0.08):
        polygon = cv2.approxPolyDP(hull, tolerance * perimeter, True)
        if len(polygon) != 4:
            continue
        # Without its outer lines, a grid looks like a # with eight tips, and any four of them cut off the rest
        if cv2.contourArea(polygon) < 0.85 * cv2.contourArea(hull):
            return None
        _, _, width, height = cv2.boundingRect(polygon)
        corners = order_corners(polygon.reshape(4, 2).astype(np.float32))
        if 0.55 <= width / height <= 1.6 and len(np.unique(corners, axis=0)) == 4:
            return corners
        return None
    return None


def order_corners(points: np.ndarray) -> np.ndarray:
    """Order the corners top-left, top-right, bottom-right, bottom-left."""
    total = points.sum(axis=1)
    difference = np.diff(points, axis=1)[:, 0]
    return np.array([
        points[total.argmin()], points[difference.argmin()],
        points[total.argmax()], points[difference.argmax()],
    ])


def _grid_score(gray: np.ndarray, corners: np.ndarray) -> float:
    """Score how clearly ten evenly spaced lines run in both directions."""
    square = straighten(gray, corners)
    lines = cv2.morphologyEx(square, cv2.MORPH_BLACKHAT, np.ones((15, 15), np.uint8))
    strengths = []
    for axis in (0, 1):
        profile = lines.mean(axis=axis)
        for i in range(10):
            position = min(GRID_SIZE - 1, i * GRID_SIZE // 9)
            strengths.append(profile[max(0, position - 6): position + 7].max())
    # The third weakest line, so that one faint or cropped edge is forgiven
    weakest = np.sort(strengths)[2]
    area = cv2.contourArea(corners) / gray.size
    return float(weakest / (_percentiles(lines, 50)[0] + 4) * area ** 0.15)


def _percentiles(image: np.ndarray, *shares: float) -> list[int]:
    # Every candidate needs these, and counting the 256 tones is far faster than np.percentile
    counts = np.bincount(image.ravel(), minlength=256).cumsum()
    return [int(np.searchsorted(counts, share / 100 * image.size)) for share in shares]
