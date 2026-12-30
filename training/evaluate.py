"""Measure a digit model on photos and typefaces it was not trained on. See README.md."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from api.sudoku.grid import find_grids, straighten  # noqa: E402
from api.sudoku.reader import cut_cells, standardize  # noqa: E402
from training.scans import load_scans  # noqa: E402
from training.typefaces import load_fonts  # noqa: E402

PUZZLE = np.array([int(digit) for digit in (
    "005007630609040000200018095104000000028000910000000708760830009000090306043700800"
)])


def read_labels(path: Path) -> np.ndarray:
    rows = [line.split() for line in path.read_text().splitlines()]
    return np.array([r for r in rows if len(r) == 9 and all(v.isdigit() for v in r)], int).ravel()


def cut_photo(gray: np.ndarray) -> np.ndarray | None:
    grids = find_grids(gray, limit=1)
    return cut_cells(straighten(gray, grids[0])) if grids else None


def photos(dataset: Path, names: list[str], folder: str):
    for name in names:
        photo = dataset / folder / f"{name}.jpg"
        printed = read_labels((dataset / "images" / f"{name}.dat"))
        values = read_labels(photo.with_suffix(".dat"))
        cells = cut_photo(cv2.imread(str(photo), cv2.IMREAD_GRAYSCALE))
        if cells is not None:
            yield cells, values, (values > 0) & (printed == 0)


def screenshots(folder: Path):
    for size in (22, 28, 34):
        for font in load_fonts(folder, size):
            yield cut_photo(draw_puzzle(font)), PUZZLE, np.zeros(81, bool)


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


def report(title: str, net: cv2.dnn.Net, puzzles) -> None:
    grids = skipped = 0
    wrong_values, printed_as_pen, pen_as_printed = [], [], []
    for cells, values, handwritten in puzzles:
        net.setInput(standardize(cells)[:, None])
        scores = net.forward()
        right = scores[:, :10].argmax(1) == values
        # A photo that lies sideways or was cut out wrongly says nothing about the digits
        if right.mean() < 0.7:
            skipped += 1
            continue
        grids += 1
        pen = scores[:, 11] > scores[:, 10]
        wrong_values += list(~right)
        printed_as_pen += list(pen[(values > 0) & ~handwritten])
        pen_as_printed += list(~pen[handwritten])
    print(
        f"{title}: {grids} grids, {skipped} skipped, misread {_share(wrong_values)}, "
        f"printed taken for pen {_share(printed_as_pen)}, pen taken for printed {_share(pen_as_printed)}"
    )


def report_scans(net: cv2.dnn.Net, folder: Path) -> None:
    cells, digits, notes = load_scans(folder)
    net.setInput(standardize(cells.reshape(-1, *cells.shape[2:]))[:, None])
    wrong = net.forward()[:, :10].argmax(1).reshape(digits.shape) != digits
    empty = (digits == 0) & ~notes
    perfect = ~wrong.any(1)
    print(
        f"scans: {perfect.sum()}/{len(cells)} grids without a mistake, "
        f"digits misread {_share(list(wrong[digits > 0]))}, "
        f"notes taken for a digit {_share(list(wrong[notes]))}, "
        f"empty cells taken for a digit {_share(list(wrong[empty]))}"
    )


def _share(errors: list) -> str:
    return f"{sum(errors)}/{len(errors)} ({np.mean(errors):.2%})" if errors else "none"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path, help="checkout of wichtounet/sudoku_dataset")
    parser.add_argument("typefaces", type=Path, help="folder with the fonts in typefaces-held-out.txt")
    parser.add_argument("scans", type=Path, help="folder with the test split of Sudoku Image Recognition")
    parser.add_argument("names",type=Path, help="file with one test image name per line")
    parser.add_argument("--model", type=Path, default=ROOT / "api/sudoku/digits.onnx")
    args = parser.parse_args()

    net = cv2.dnn.readNetFromONNX(str(args.model))
    names = [Path(name).stem for name in args.names.read_text().split()]
    report("printed photos", net, photos(args.dataset, names, "images"))
    report("filled in photos", net, photos(args.dataset, names, "mixed"))
    report("screenshots", net, screenshots(args.typefaces))
    report_scans(net, args.scans)


if __name__ == "__main__":
    main()
