"""Train the digit model behind the photo import. See README.md for the setup."""
from __future__ import annotations

import argparse
import gzip
import sys
from pathlib import Path

import cv2
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from api.sudoku.grid import find_grids, straighten  # noqa: E402
from api.sudoku.reader import CELL_SIZE, cut_cells, standardize  # noqa: E402
from training.scans import load_scans  # noqa: E402
from training.typefaces import draw_digits, load_fonts  # noqa: E402

BATCH = 128
PASTED_PER_BATCH = 64  # of each kind, handwritten and printed
EMPTY_PER_BATCH = 16
SCANNED_PER_BATCH = 128
UNKNOWN = -1  # the scans do not tell print from handwriting
rng = np.random.default_rng(0)


class DigitNet(nn.Module):
    """Scores for empty and 1 to 9, followed by printed and handwritten."""

    def __init__(self) -> None:
        super().__init__()

        def block(inputs: int, outputs: int) -> nn.Sequential:
            return nn.Sequential(
                nn.Conv2d(inputs, outputs, 3, padding=1), nn.BatchNorm2d(outputs), nn.ReLU(),
            )

        self.features = nn.Sequential(
            block(1, 24), block(24, 24), nn.MaxPool2d(2),
            block(24, 48), block(48, 48), nn.MaxPool2d(2),
            block(48, 96), nn.MaxPool2d(2),
            nn.Flatten(), nn.Dropout(0.3), nn.Linear(96 * 25, 96), nn.ReLU(),
        )
        self.digit = nn.Linear(96, 10)
        self.style = nn.Linear(96, 2)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        features = self.features(x)
        return torch.cat([self.digit(features), self.style(features)], 1)


def read_labels(path: Path) -> np.ndarray:
    rows = [line.split() for line in path.read_text().splitlines()]
    return np.array([r for r in rows if len(r) == 9 and all(v.isdigit() for v in r)], int)


def load_grids(dataset: Path, names: list[str]) -> tuple[np.ndarray, np.ndarray, np.ndarray, list[Path]]:
    """Each puzzle exists twice: as printed, and with every empty cell filled in by hand."""
    cells, digits, handwritten, photos = [], [], [], []
    for name in names:
        printed = None
        for folder in ("images", "mixed"):
            photo = dataset / folder / f"{name}.jpg"
            labels = photo.with_suffix(".dat")
            if not (photo.exists() and labels.exists()):
                continue
            values = read_labels(labels)
            if folder == "images":
                printed = values
            gray = cv2.imread(str(photo), cv2.IMREAD_GRAYSCALE)
            grids = find_grids(gray, limit=1)
            if printed is None or values.shape != (9, 9) or not grids:
                continue
            cells.append(cut_cells(straighten(gray, grids[0])))
            digits.append(values.ravel())
            handwritten.append(((values > 0) & (printed == 0)).ravel().astype(int))
            photos.append(photo)
    return np.array(cells), np.array(digits), np.array(handwritten), photos


def load_mnist(folder: Path) -> tuple[np.ndarray, np.ndarray]:
    images = gzip.decompress((folder / "train-images-idx3-ubyte.gz").read_bytes())
    labels = gzip.decompress((folder / "train-labels-idx1-ubyte.gz").read_bytes())
    x = np.frombuffer(images, np.uint8, offset=16).reshape(-1, 28, 28)
    y = np.frombuffer(labels, np.uint8, offset=8)
    return x[y > 0], y[y > 0]


def draw_european_digit() -> tuple[np.ndarray, int]:
    """Draw a 1 with a long upstroke or a 7 with a bar, which are rare in MNIST."""
    digit = int(rng.choice([1, 7]))
    if digit == 1:
        top = (rng.uniform(14, 18), rng.uniform(3, 6))
        strokes = [[(rng.uniform(6, 11), rng.uniform(9, 15)), top,
                    (rng.uniform(13, 18), rng.uniform(22, 25))]]
        if rng.random() < 0.3:
            strokes.append([(9, 24), (rng.uniform(18, 21), 24)])
    else:
        strokes = [
            [(rng.uniform(5, 8), rng.uniform(4, 7)), (rng.uniform(18, 22), rng.uniform(3, 6)),
             (rng.uniform(10, 14), rng.uniform(22, 25))],
            [(rng.uniform(8, 11), rng.uniform(13, 15)), (rng.uniform(18, 21), rng.uniform(12, 15))],
        ]
    image = np.zeros((28 * 4, 28 * 4), np.uint8)
    thickness = int(rng.integers(6, 12))
    for stroke in strokes:
        points = (np.array(stroke) * 4 + rng.normal(0, 2, (len(stroke), 2))).astype(np.int32)
        cv2.polylines(image, [points], False, 255, thickness, cv2.LINE_AA)
    return cv2.resize(image, (28, 28), interpolation=cv2.INTER_AREA), digit


def draw_empty_cell() -> np.ndarray:
    """Draw an empty cell of a screenshot, which has no paper grain and crisp lines."""
    # The size and the line positions are those of the area that cut_cells takes per cell
    size = 68
    cell = np.full((size, size), rng.uniform(170, 255), np.float32)
    for vertical in (False, True):
        for position in (2, size - 2):
            half = rng.uniform(0.5, 3)
            start, end = (round(max(0, position + offset)) for offset in (-half, half))
            line = np.s_[:, start:end] if vertical else np.s_[start:end, :]
            cell[line] = rng.uniform(0, 170)
    return cv2.resize(cell, (CELL_SIZE, CELL_SIZE), interpolation=cv2.INTER_AREA)


def paste_digit(cell: np.ndarray, digit: np.ndarray, tilt: float, smallest: int = 22) -> np.ndarray:
    if rng.random() < 0.5:
        # As coarse as MNIST, so that sharpness does not give a printed digit away
        digit = cv2.resize(digit, (28, 28), interpolation=cv2.INTER_AREA)
    size = int(rng.integers(smallest, 36))
    shrinks = size < len(digit)
    ink = cv2.resize(digit, (size, size), interpolation=cv2.INTER_AREA if shrinks else cv2.INTER_LINEAR)
    rotation = cv2.getRotationMatrix2D((size / 2, size / 2), rng.uniform(-tilt, tilt), 1)
    ink = cv2.warpAffine(ink, rotation, (size, size)) / 255 * rng.uniform(0.5, 1)
    top, left = rng.integers(0, CELL_SIZE + 1 - size, 2)
    result = cell.astype(float)
    area = result[top: top + size, left: left + size]
    area[:] = area * (1 - ink) + rng.uniform(10, 90) * ink
    return result


def distort(cell: np.ndarray) -> np.ndarray:
    center = (CELL_SIZE / 2, CELL_SIZE / 2)
    matrix = cv2.getRotationMatrix2D(center, rng.uniform(-9, 9), rng.uniform(0.82, 1.18))
    matrix[:, 2] += rng.uniform(-4, 4, 2)
    matrix[0, 1] += rng.uniform(-0.15, 0.15)
    result = cv2.warpAffine(
        cell.astype(np.float32), matrix, (CELL_SIZE, CELL_SIZE), borderMode=cv2.BORDER_REPLICATE,
    )
    if rng.random() < 0.3:
        result = cv2.GaussianBlur(result, (3, 3), rng.uniform(0.4, 1.3))
    noise = rng.normal(0, rng.uniform(0, 7), result.shape)
    return np.clip(result * rng.uniform(0.6, 1.2) + noise, 0, 255)


def batches(cells, digits, handwritten, mnist, typeset, scans):
    empty = cells[digits == 0]
    scanned_cells, scanned_digits = scans[0].reshape(-1, CELL_SIZE, CELL_SIZE), scans[1].ravel()

    def background() -> np.ndarray:
        return draw_empty_cell() if rng.random() < 0.5 else empty[rng.integers(len(empty))]

    order = rng.permutation(len(cells))
    for start in range(0, len(cells), BATCH):
        chosen = order[start: start + BATCH]
        x, y, h = list(cells[chosen]), list(digits[chosen]), list(handwritten[chosen])
        # Both kinds are pasted on the same backgrounds. With only handwriting pasted,
        # the model takes any clean digit in an unknown typeface for handwriting.
        for _ in range(PASTED_PER_BATCH):
            if rng.random() < 0.15:
                ink, digit = draw_european_digit()
            else:
                i = rng.integers(len(mnist[0]))
                ink, digit = mnist[0][i], int(mnist[1][i])
            # Some people write small, and the scans teach that small digits are notes
            x.append(paste_digit(background(), ink, tilt=12, smallest=14))
            y.append(digit)
            h.append(1)

            i = rng.integers(len(typeset[0]))
            x.append(paste_digit(background(), typeset[0][i], tilt=3))
            y.append(int(typeset[1][i]))
            h.append(0)
        for _ in range(EMPTY_PER_BATCH):
            x.append(draw_empty_cell())
            y.append(0)
            h.append(0)
        chosen = rng.integers(len(scanned_cells), size=SCANNED_PER_BATCH)
        x += list(scanned_cells[chosen])
        y += list(scanned_digits[chosen])
        h += [UNKNOWN] * SCANNED_PER_BATCH
        images = standardize(np.stack([distort(cell) for cell in x]))
        yield torch.from_numpy(images)[:, None], torch.tensor(y), torch.tensor(h)


def fit(cells, digits, handwritten, mnist, typeset, scans, epochs: int) -> DigitNet:
    cells = cells.reshape(-1, CELL_SIZE, CELL_SIZE)
    digits, handwritten = digits.ravel(), handwritten.ravel()
    net = DigitNet()
    optimizer = torch.optim.AdamW(net.parameters(), 1e-3, weight_decay=1e-3)
    steps = epochs * -(-len(cells) // BATCH)
    schedule = torch.optim.lr_scheduler.OneCycleLR(optimizer, 4e-3, total_steps=steps)
    for epoch in range(epochs):
        net.train()
        losses = []
        for x, y, h in batches(cells, digits, handwritten, mnist, typeset, scans):
            scores = net(x)
            filled = (y > 0) & (h != UNKNOWN)
            loss = F.cross_entropy(scores[:, :10], y, label_smoothing=0.03)
            loss = loss + 0.5 * F.cross_entropy(scores[filled, 10:], h[filled])
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            schedule.step()
            losses.append(loss.item())
        print(f"epoch {epoch + 1}/{epochs} loss {np.mean(losses):.3f}", flush=True)
    return net.eval()


def match(net: DigitNet, cells: np.ndarray, digits: np.ndarray) -> float:
    """Return the share of cells in which the model agrees with the labels."""
    with torch.no_grad():
        scores = net(torch.from_numpy(standardize(cells))[:, None])
    return float((scores[:, :10].argmax(1).numpy() == digits).mean())


def cut_like_labels(net: DigitNet, photo: Path, digits: np.ndarray) -> np.ndarray:
    """Cut and turn a photo in every possible way, and return the cells that fit its labels best."""
    gray = cv2.imread(str(photo), cv2.IMREAD_GRAYSCALE)
    versions = [
        cut_cells(np.rot90(straighten(gray, corners), quarter_turns).copy())
        for corners in find_grids(gray)
        for quarter_turns in range(4)
    ]
    return max(versions, key=lambda cells: match(net, cells, digits))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path, help="checkout of wichtounet/sudoku_dataset")
    parser.add_argument("mnist", type=Path, help="folder with the two MNIST training files")
    parser.add_argument("typefaces", type=Path, help="folder with the fonts in typefaces.txt")
    parser.add_argument("scans", type=Path, help="folder with the train split of Sudoku Image Recognition")
    parser.add_argument("names", type=Path, help="newspaper-train.txt")
    parser.add_argument("--epochs", type=int, default=20)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--output", type=Path, default=ROOT / "api/sudoku/digits.onnx")
    args = parser.parse_args()

    global rng
    rng = np.random.default_rng(args.seed)
    torch.manual_seed(args.seed)
    mnist = load_mnist(args.mnist)
    typeset = draw_digits(load_fonts(args.typefaces, size=96))
    cells, digits, handwritten, photos = load_grids(args.dataset, args.names.read_text().split())
    excluded = (ROOT / "training/scans-excluded.txt").read_text().split()
    scans = load_scans(args.scans, excluded)[:2]
    print(f"{len(cells)} training grids, {len(scans[0])} scans", flush=True)

    draft = fit(cells, digits, handwritten, mnist, typeset, scans, 3)
    # Some photos lie sideways, and in some the best scored outline is not the grid
    wrong = [i for i in range(len(cells)) if match(draft, cells[i], digits[i]) < 0.8]
    for i in wrong:
        cells[i] = cut_like_labels(draft, photos[i], digits[i])
    keep = np.array([match(draft, c, d) >= 0.8 for c, d in zip(cells, digits)])
    print(f"{len(wrong)} grids cut again, {(~keep).sum()} dropped", flush=True)

    net = fit(cells[keep], digits[keep], handwritten[keep], mnist, typeset, scans, args.epochs)
    torch.onnx.export(
        net, torch.zeros(1, 1, CELL_SIZE, CELL_SIZE), str(args.output),
        input_names=["cells"], output_names=["scores"],
        dynamic_axes={"cells": {0: "n"}, "scores": {0: "n"}}, dynamo=False,
    )
    print(f"saved {args.output}")


if __name__ == "__main__":
    main()
