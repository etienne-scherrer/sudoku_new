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


def find_grids(gray: np.ndarray, limit: int = 3) -> list[np.ndarray]:
    """Return the corners of the most grid-like quadrilaterals, best first."""
    scale = 1000 / max(gray.shape)
    interpolation = cv2.INTER_AREA if scale < 1 else cv2.INTER_CUBIC
    small = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=interpolation)

    scored = [(_grid_score(small, corners), corners) for corners in _quadrilaterals(small)]
    scored.sort(key=lambda entry: entry[0], reverse=True)

    best: list[np.ndarray] = []
    for _, corners in scored:
        # Different thresholds find the same outline a few pixels apart
        if all(np.abs(corners - other).max() > 15 for other in best):
            best.append(corners)
        if len(best) == limit:
            break
    return [corners / scale for corners in best]


def straighten(gray: np.ndarray, corners: np.ndarray) -> np.ndarray:
    """Warp the quadrilateral to a square of GRID_SIZE pixels."""
    end = GRID_SIZE - 1
    target = np.array([[0, 0], [end, 0], [end, end], [0, end]], np.float32)
    transform = cv2.getPerspectiveTransform(corners.astype(np.float32), target)
    return cv2.warpPerspective(gray, transform, (GRID_SIZE, GRID_SIZE))


def _quadrilaterals(gray: np.ndarray) -> list[np.ndarray]:
    blurred = cv2.GaussianBlur(gray, (5, 5), 0)
    found = []
    for block_size, offset, dilation in _MASKS:
        ink = cv2.adaptiveThreshold(
            blurred, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, block_size, offset,
        )
        mask = cv2.dilate(ink, np.ones((dilation, dilation), np.uint8))
        contours, _ = cv2.findContours(mask, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
        for contour in sorted(contours, key=cv2.contourArea, reverse=True)[:6]:
            if cv2.contourArea(contour) < gray.size * 0.06:
                break
            corners = _corners(contour)
            if corners is not None:
                found.append(corners)
    return found


def _corners(contour: np.ndarray) -> np.ndarray | None:
    hull = cv2.convexHull(contour)
    perimeter = cv2.arcLength(hull, True)
    for tolerance in (0.02, 0.04, 0.06, 0.08):
        polygon = cv2.approxPolyDP(hull, tolerance * perimeter, True)
        if len(polygon) != 4:
            continue
        _, _, width, height = cv2.boundingRect(polygon)
        corners = _order_corners(polygon.reshape(4, 2).astype(np.float32))
        if 0.55 <= width / height <= 1.6 and len(np.unique(corners, axis=0)) == 4:
            return corners
        return None
    return None


def _order_corners(points: np.ndarray) -> np.ndarray:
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
    return float(weakest / (np.median(lines) + 4) * area ** 0.15)
