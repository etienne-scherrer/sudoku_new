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

# For aligning rough corners: they become a square frame inside a larger area
_FRAME, _BORDER = 288, 144
_AREA = _FRAME + 2 * _BORDER


def _spacings() -> np.ndarray:
    """List where the first and the last of ten lines could be, around the center of the area."""
    return np.array([
        (first, first + 9 * step)
        for step in np.arange(20, 48, 0.25)
        for first in range(int(_AREA - 9 * step))
        if first < _AREA / 2 < first + 9 * step
    ])


_ENDS = _spacings()
_STEPS = np.diff(_ENDS, axis=1) / 9
_ON_LINES = np.rint(_ENDS[:, :1] + _STEPS * np.arange(10)).astype(int)
_OFF_LINES = np.rint(_ENDS[:, :1] + _STEPS * (np.arange(9) + 0.5)).astype(int)
# The lines around the boxes are thicker, and some apps draw no others
_LINE_WEIGHTS = [1.5, 1, 1, 1.5, 1, 1, 1.5, 1, 1, 1.5]


def align(gray: np.ndarray, corners: np.ndarray) -> np.ndarray:
    """Move the corners so that ten evenly spaced lines fit in both directions."""
    small, scale = _scale(gray)
    near, far = _BORDER, _BORDER + _FRAME - 1
    frame = np.array([[near, near], [far, near], [far, far], [near, far]], np.float32)
    transform = cv2.getPerspectiveTransform((corners * scale).astype(np.float32), frame)
    # The border shows what lies around the corners, because the grid may be larger
    area = cv2.warpPerspective(small, transform, (_AREA, _AREA), borderMode=cv2.BORDER_REPLICATE)
    if _is_dark(area[near:far, near:far]):
        area = 255 - area
    ink = cv2.morphologyEx(area, cv2.MORPH_BLACKHAT, np.ones((9, 9), np.uint8))

    left, right = _outer_lines(ink)
    top, bottom = (line[:, ::-1] for line in _outer_lines(ink.T.copy()))
    aligned = np.array([[_crossing(top, left), _crossing(top, right), _crossing(bottom, right), _crossing(bottom, left)]])
    aligned = cv2.perspectiveTransform(aligned.astype(np.float32), np.linalg.inv(transform))[0]
    height, width = small.shape
    return np.clip(aligned, 0, [width - 1, height - 1]) / scale


def find_grids(gray: np.ndarray, limit: int = 8) -> list[np.ndarray]:
    """Return the corners of the most grid-like quadrilaterals, best first."""
    small, scale = _scale(gray)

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
    return 255 - square if _is_dark(square) else square


def _is_dark(square: np.ndarray) -> bool:
    # The ground covers most of the square. It is compared with the other tones and not
    # with a fixed brightness, because a dim photo is as dark as a dark mode.
    darkest, ground, lightest = _percentiles(square, 2, 50, 98)
    return ground < (darkest + lightest) / 2


def _outer_lines(ink: np.ndarray) -> list[np.ndarray]:
    """Find the first and the last of ten upright lines, each as an upper and a lower point."""
    lines = cv2.morphologyEx(ink, cv2.MORPH_OPEN, np.ones((21, 1), np.uint8)).astype(np.float32)
    inside = slice(_BORDER, _BORDER + _FRAME)
    # Capped, so that ten faint lines count for more than one strong one
    lines = np.minimum(lines, max(8, np.percentile(lines[inside, inside], 97)))
    lines = cv2.dilate(lines, np.ones((1, 3), np.uint8))

    third = _FRAME // 3
    upper, middle, lower = (_fit(lines[_BORDER + i * third:][:third].mean(axis=0)) for i in range(3))
    first, last = _ENDS[np.argmax(upper + middle + lower)]
    # In a photo taken at an angle, the lines are not quite parallel
    close = np.abs(_ENDS - [first, last]).max(axis=1) <= 24
    (x1, x2), (x3, x4) = (_ENDS[np.argmax(np.where(close, fit, -np.inf))] for fit in (upper, lower))
    y1, y2 = _BORDER + third / 2, _BORDER + 2.5 * third
    return [np.array([[x1, y1], [x3, y2]]), np.array([[x2, y1], [x4, y2]])]


def _fit(profile: np.ndarray) -> np.ndarray:
    """Score every spacing by the ink on its ten lines, less the ink halfway between them."""
    return np.average(profile[_ON_LINES], axis=1, weights=_LINE_WEIGHTS) - profile[_OFF_LINES].mean(axis=1)


def _crossing(one: np.ndarray, two: np.ndarray) -> np.ndarray:
    (x1, y1), (x2, y2) = one
    (x3, y3), (x4, y4) = two
    share = ((x3 - x1) * (y4 - y3) - (y3 - y1) * (x4 - x3)) / ((x2 - x1) * (y4 - y3) - (y2 - y1) * (x4 - x3))
    return one[0] + share * (one[1] - one[0])


def _scale(gray: np.ndarray) -> tuple[np.ndarray, float]:
    """Bring every photo to the size that the thresholds were tuned for."""
    scale = 1000 / max(gray.shape)
    interpolation = cv2.INTER_AREA if scale < 1 else cv2.INTER_CUBIC
    return cv2.resize(gray, None, fx=scale, fy=scale, interpolation=interpolation), scale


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
