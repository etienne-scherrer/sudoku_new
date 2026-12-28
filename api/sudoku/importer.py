from __future__ import annotations

import cv2
import numpy as np
import pytesseract

from .board import Board


class SudokuImportError(RuntimeError):
    """Raised for expected, user-facing import failures (bad image, no grid found)."""


def _order_points(pts: np.ndarray) -> np.ndarray:
    """Order 4 corner points: top-left, top-right, bottom-right, bottom-left."""
    rect = np.zeros((4, 2), dtype=np.float32)
    s = pts.sum(axis=1)
    rect[0] = pts[np.argmin(s)]
    rect[2] = pts[np.argmax(s)]
    diff = np.diff(pts, axis=1)
    rect[1] = pts[np.argmin(diff)]
    rect[3] = pts[np.argmax(diff)]
    return rect


class Importer:
    def import_image(self, image_bytes: bytes) -> Board:
        buf = np.frombuffer(image_bytes, np.uint8)
        # imdecode returns None for undecodable data but throws on an empty buffer
        gray = cv2.imdecode(buf, cv2.IMREAD_GRAYSCALE) if buf.size else None
        if gray is None:
            raise SudokuImportError("Failed to decode image")

        # Adaptive threshold for contour detection (no morphological closing —
        # closing merges surrounding text in newspaper photos, breaking detection)
        binary = cv2.adaptiveThreshold(
            gray, 255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV,
            11, 2,
        )

        # Find the largest roughly-square 4-sided contour (the grid)
        contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        min_area = gray.shape[0] * gray.shape[1] * 0.10
        grid_contour = None
        for cnt in sorted(contours, key=cv2.contourArea, reverse=True):
            if cv2.contourArea(cnt) < min_area:
                break
            peri = cv2.arcLength(cnt, True)
            for eps in (0.02, 0.03, 0.04, 0.05):
                approx = cv2.approxPolyDP(cnt, eps * peri, True)
                if len(approx) == 4:
                    x, y, w, h = cv2.boundingRect(approx)
                    if 0.55 <= w / max(h, 1) <= 1.6:
                        grid_contour = approx
                        break
            if grid_contour is not None:
                break

        if grid_contour is None:
            raise SudokuImportError(
                "No sudoku grid detected in this image. Try a clearer photo or screenshot."
            )

        # Warp the grayscale image to 450x450 for smooth interpolation
        pts = grid_contour.reshape(4, 2).astype(np.float32)
        rect = _order_points(pts)
        dst = np.array([[0, 0], [449, 0], [449, 449], [0, 449]], dtype=np.float32)
        M = cv2.getPerspectiveTransform(rect, dst)
        warped = cv2.warpPerspective(gray, M, (450, 450))

        # Remove grid lines: find long horizontal/vertical runs and paint them white.
        # Kernel length 40 (>80% of a 50px cell) catches only true grid lines, not digit strokes.
        # Dilation of 1px covers line thickness without encroaching on the 5px-inset inner region.
        _, warped_bin = cv2.threshold(warped, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
        h_lines = cv2.morphologyEx(
            warped_bin, cv2.MORPH_OPEN,
            cv2.getStructuringElement(cv2.MORPH_RECT, (40, 1)), iterations=1,
        )
        v_lines = cv2.morphologyEx(
            warped_bin, cv2.MORPH_OPEN,
            cv2.getStructuringElement(cv2.MORPH_RECT, (1, 40)), iterations=1,
        )
        grid_mask = cv2.dilate(
            cv2.bitwise_or(h_lines, v_lines),
            np.ones((3, 3), np.uint8), iterations=1,
        )
        warped_clean = warped.copy()
        warped_clean[grid_mask > 0] = 255

        cell_size = 50
        inset = 5
        board = Board.empty()

        for r in range(9):
            for c in range(9):
                y0 = r * cell_size
                x0 = c * cell_size
                inner = warped_clean[
                    y0 + inset: y0 + cell_size - inset,
                    x0 + inset: x0 + cell_size - inset,
                ]
                cell_img = cv2.resize(inner, (100, 100), interpolation=cv2.INTER_LANCZOS4)

                # Binarize: pixels below 128 are ink
                cell_bin = np.where(cell_img < 128, 0, 255).astype(np.uint8)

                # Remove isolated noise specks (2x2 open removes single-pixel and 2-pixel groups).
                # Density is measured on the denoised mask so sparse caption/texture noise
                # falls below the threshold while real digit strokes (>=3px wide) survive.
                digit_mask = cv2.morphologyEx(
                    cv2.bitwise_not(cell_bin),
                    cv2.MORPH_OPEN, np.ones((2, 2), np.uint8),
                )
                if np.sum(digit_mask > 0) / (100 * 100) < 0.018:
                    continue

                # Bold digits slightly before OCR: erode expands ink (0-valued) pixels
                cell_bold = cv2.erode(self._drop_specks(cell_bin), np.ones((2, 2), np.uint8), iterations=1)
                d = self._ocr_cell(self._center_ink(cell_bold))
                if d:
                    board.set_value(r, c, d)

        # Remove digits that conflict with an earlier-placed digit in their row/column/box.
        # OCR noise (e.g. caption text bleeding into edge cells) is typically positional;
        # real puzzle digits are placed first in row-major order and win ties.
        consistent = Board.empty()
        for r in range(9):
            for c in range(9):
                v = board.get_value(r, c)
                if v and consistent.is_safe(r, c, v):
                    consistent.set_value(r, c, v)

        return consistent

    @staticmethod
    def _drop_specks(cell: np.ndarray) -> np.ndarray:
        """Erase ink blobs far smaller than the digit; a few stray pixels can blank out the OCR."""
        _, labels, stats, _ = cv2.connectedComponentsWithStats(cv2.bitwise_not(cell), connectivity=8)
        areas = stats[:, cv2.CC_STAT_AREA].copy()
        areas[0] = 0  # label 0 is the background
        specks = np.flatnonzero(areas < areas.max() * 0.1)
        cleaned = cell.copy()
        cleaned[np.isin(labels, specks)] = 255
        return cleaned

    @staticmethod
    def _center_ink(cell: np.ndarray, margin: int = 20) -> np.ndarray:
        """Crop to the ink and add an even margin; Tesseract misreads off-center digits."""
        x, y, w, h = cv2.boundingRect(cv2.bitwise_not(cell))
        return cv2.copyMakeBorder(
            cell[y: y + h, x: x + w], margin, margin, margin, margin,
            cv2.BORDER_CONSTANT, value=255,
        )

    @staticmethod
    def _ocr_cell(img: np.ndarray) -> int:
        """Try multiple Tesseract PSM modes; return digit 1-9 or 0."""
        for psm in (10, 8, 7):
            result = pytesseract.image_to_string(
                img, config=f"--psm {psm} -c tessedit_char_whitelist=123456789",
            )
            try:
                d = int(result.strip())
                if 1 <= d <= 9:
                    return d
            except ValueError:
                pass
        return 0
