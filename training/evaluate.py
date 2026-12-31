"""Measure a digit model, and the import built on it, on images it was not trained on. See README.md."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from api.sudoku import reader  # noqa: E402
from api.sudoku.grid import find_grids, straighten  # noqa: E402
from api.sudoku.importer import GridNotFoundError, Importer  # noqa: E402
from training.scans import load_scans, read_digits  # noqa: E402
from training.typefaces import load_fonts  # noqa: E402

PUZZLE = np.array([int(digit) for digit in (
    "005007630609040000200018095104000000028000910000000708760830009000090306043700800"
)])


def read_labels(path: Path) -> np.ndarray:
    rows = [line.split() for line in path.read_text().splitlines()]
    return np.array([r for r in rows if len(r) == 9 and all(v.isdigit() for v in r)], int).ravel()


def newspapers(dataset: Path, names: list[str], folder: str):
    for name in names:
        photo = dataset / folder / f"{name}.jpg"
        if photo.exists() and photo.with_suffix(".dat").exists():
            yield photo.read_bytes(), read_labels(photo.with_suffix(".dat"))


def scans(folder: Path):
    for line in (folder / "metadata.jsonl").read_text().splitlines():
        entry = json.loads(line)
        photo = folder / entry["file_name"].replace("\\", "/")
        yield photo.read_bytes(), read_digits(entry)[0]


def report_import(title: str, photos) -> None:
    """Import photos exactly as the app does, and compare the result with the labels."""
    total = perfect = not_found = misread = hidden = needless = 0
    for photo, values in photos:
        total += 1
        try:
            grid = Importer().import_image(photo).grid
        except GridNotFoundError:
            not_found += 1
            continue
        cells = [cell for row in grid for cell in row]
        wrong = np.array([cell["value"] for cell in cells]) != values
        marked = np.array([cell["uncertain"] for cell in cells])
        perfect += not wrong.any()
        misread += wrong.sum()
        hidden += (wrong & ~marked).sum()
        needless += (marked & ~wrong).sum()
    print(
        f"{title}: {perfect}/{total} without a mistake, {not_found} without a grid, "
        f"{misread}/{81 * (total - not_found)} cells misread, {hidden} of them not marked for review, "
        f"{needless} marked needlessly", flush=True,
    )


def draw_puzzle(font) -> np.ndarray:
    margin, cell = 40, 44
    image = Image.new("L", (2 * margin + 9 * cell,) * 2, 235)
    draw = ImageDraw.Draw(image)
    for i in range(10):
        width, position, end = 3 if i % 3 == 0 else 1, margin + i * cell, margin + 9 * cell
        draw.line((margin, position, end, position), fill=20, width=width)
        draw.line((position, margin, position, end), fill=20, width=width)
    for i, digit in enumerate(PUZZLE):
        if digit:
            row, column = divmod(i, 9)
            center = (margin + (column + 0.5) * cell, margin + (row + 0.5) * cell)
            draw.text(center, str(digit), font=font, fill=20, anchor="mm")
    return np.array(image)


def report_typefaces(folder: Path) -> None:
    misread, taken_for_pen = [], []
    for size in (22, 28, 34):
        for font in load_fonts(folder, size):
            image = draw_puzzle(font)
            readings = reader.read_cells(straighten(image, find_grids(image, limit=1)[0]))
            misread += [reading.value != digit for reading, digit in zip(readings, PUZZLE)]
            taken_for_pen += [reading.handwriting > 0.5 for reading, digit in zip(readings, PUZZLE) if digit]
    print(f"typefaces: cells misread {_share(misread)}, printed taken for pen {_share(taken_for_pen)}", flush=True)


def report_notes(folder: Path) -> None:
    """Read cells that are cut out by their labels, so that only the model is measured."""
    cells, digits, notes = load_scans(folder)
    net = cv2.dnn.readNetFromONNX(str(reader._MODEL))
    values = []
    for grid in cells:
        net.setInput(reader.standardize(grid)[:, None])
        values.append(net.forward()[:, :10].argmax(1))
    wrong = np.array(values) != digits
    print(
        f"cells: digits misread {_share(wrong[digits > 0])}, notes taken for a digit {_share(wrong[notes])}, "
        f"empty cells taken for a digit {_share(wrong[(digits == 0) & ~notes])}", flush=True,
    )


def _share(errors) -> str:
    return f"{sum(errors)}/{len(errors)} ({np.mean(errors):.2%})"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path, help="checkout of wichtounet/sudoku_dataset")
    parser.add_argument("typefaces", type=Path, help="folder with the fonts in typefaces-held-out.txt")
    parser.add_argument("scans", type=Path, help="folder with the val or test split of Sudoku Image Recognition")
    parser.add_argument("names", type=Path, help="newspaper-val.txt or newspaper-test.txt")
    parser.add_argument("--model", type=Path, default=reader._MODEL)
    args = parser.parse_args()

    reader._MODEL = args.model
    names = args.names.read_text().split()
    report_import("empty newspaper puzzles", newspapers(args.dataset, names, "images"))
    report_import("filled in newspaper puzzles", newspapers(args.dataset, names, "mixed"))
    report_import("screenshots and photos", scans(args.scans))
    report_notes(args.scans)
    report_typefaces(args.typefaces)


if __name__ == "__main__":
    main()
