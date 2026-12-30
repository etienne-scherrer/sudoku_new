"""Load the Sudoku Image Recognition dataset: screenshots and photos, most of them with pencil notes."""
from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np

from api.sudoku.grid import find_grids, straighten
from api.sudoku.reader import cut_cells


def load_scans(folder: Path) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return the cells, their digits and which of them hold only notes. Notes count as empty."""
    cells, digits, notes = [], [], []
    for line in (folder / "metadata.jsonl").read_text().splitlines():
        entry = json.loads(line)
        gray = cv2.imread(str(folder / entry["file_name"].replace("\\", "/")), cv2.IMREAD_GRAYSCALE)
        if gray is None:
            continue
        flags = np.array(entry["cells"]).reshape(81, 10)
        solved = flags[:, 0] == 1
        cells.append(cut_cells(straighten(gray, _corners(gray, entry["keypoints"]))))
        digits.append(np.where(solved, flags[:, 1:].argmax(1) + 1, 0))
        notes.append(~solved & flags[:, 1:].any(1))
    return np.array(cells), np.array(digits), np.array(notes)


def _corners(gray: np.ndarray, keypoints: list[float]) -> np.ndarray:
    """Cut the grid out as the app would, or by its label where the app cannot find it."""
    top_left, bottom_left, bottom_right, top_right = np.array(keypoints, np.float32).reshape(4, 2)
    labeled = np.array([top_left, top_right, bottom_right, bottom_left])
    tolerance = 0.05 * np.linalg.norm(bottom_right - top_left)
    for found in find_grids(gray):
        if np.abs(found - labeled).max() < tolerance:
            return found
    return labeled
