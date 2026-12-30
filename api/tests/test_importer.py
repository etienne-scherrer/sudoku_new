from pathlib import Path

import cv2
import numpy as np
import pytest

from api.sudoku.board import Board
from api.sudoku.hints import find_hint
from api.sudoku.importer import Importer, SudokuImportError

FIXTURES = Path(__file__).parent / "fixtures"

# Transcribed by eye from the photos (0 = empty).
PRINTED = {
    "newspaper-tilted.png": [
        "400038009",
        "001000000",
        "000070030",
        "300207000",
        "602080905",
        "000501007",
        "050010000",
        "000000700",
        "100420006",
    ],
    "thin-typeface.png": [
        "005007630",
        "609040000",
        "200018095",
        "104000000",
        "028000910",
        "000000708",
        "760830009",
        "000090306",
        "043700800",
    ],
    "newspaper-framed.png": [
        "039100000",
        "408060002",
        "200580700",
        "800000000",
        "020009000",
        "306000049",
        "000010030",
        "040300008",
        "700000400",
    ],
}

HALF_FILLED = {
    "half-filled.jpg": [
        "927000604",
        "083607920",
        "056000070",
        "000328000",
        "200060003",
        "300475000",
        "019000060",
        "632709140",
        "700006009",
    ],
    "half-filled-sideways.jpg": [
        "780906200",
        "500470836",
        "040500791",
        "078000400",
        "100745689",
        "054000170",
        "867153900",
        "300864517",
        "415297368",
    ],
}

# The digits in half-filled.jpg that were written with a pen, as (row, column).
PEN = {(0, 1), (0, 2), (0, 6), (2, 2), (5, 0), (6, 2), (7, 0), (8, 5)}


def scan(photo):
    return Importer().import_image((FIXTURES / photo).read_bytes())


def values(grid):
    return ["".join(str(cell["value"]) for cell in row) for row in grid]


@pytest.mark.parametrize("photo", PRINTED)
def test_reads_every_digit_of_a_printed_puzzle(photo):
    assert values(scan(photo)) == PRINTED[photo]


@pytest.mark.parametrize("photo", HALF_FILLED)
def test_marks_every_misread_cell_of_a_half_filled_puzzle_as_uncertain(photo):
    grid = scan(photo)

    misread = [
        grid[r][c]
        for r in range(9) for c in range(9)
        if grid[r][c]["value"] != int(HALF_FILLED[photo][r][c])
    ]
    assert len(misread) <= 2
    assert all(cell["uncertain"] for cell in misread)


def test_tells_pen_from_print():
    grid = scan("half-filled.jpg")

    editable = {
        (r, c) for r in range(9) for c in range(9)
        if grid[r][c]["value"] and not grid[r][c]["readOnly"]
    }
    assert len(editable ^ PEN) <= 1


def test_scan_of_a_thin_typeface_leads_to_a_hint():
    grid = scan("thin-typeface.png")

    assert find_hint(Board.from_array(grid))["kind"] == "step"


def test_asks_to_check_digits_that_only_the_puzzle_shows_to_be_printed(monkeypatch):
    thin = scan("thin-typeface.png")
    monkeypatch.setattr("api.sudoku.importer.recover_printed", lambda readings: set())
    as_read = scan("thin-typeface.png")

    recovered = [
        thin[r][c]
        for r in range(9) for c in range(9)
        if thin[r][c]["readOnly"] and not as_read[r][c]["readOnly"]
    ]
    assert recovered
    assert all(cell["uncertain"] for cell in recovered)


def test_leaves_empty_cells_editable():
    grid = scan("newspaper-framed.png")

    assert not any(cell["readOnly"] for row in grid for cell in row if cell["value"] == 0)


@pytest.mark.parametrize("data", [b"", b"not an image"])
def test_rejects_data_that_is_not_an_image(data):
    with pytest.raises(SudokuImportError):
        Importer().import_image(data)


def photo_of_squares():
    image = np.full((600, 600), 220, np.uint8)
    cv2.rectangle(image, (60, 60), (540, 540), 0, 4)
    cv2.circle(image, (300, 300), 150, 0, 12)
    return image


@pytest.mark.parametrize(
    "image",
    [np.full((600, 600), 220, np.uint8), photo_of_squares()],
    ids=["blank page", "frame without a sudoku"],
)
def test_rejects_a_photo_without_a_sudoku(image):
    with pytest.raises(SudokuImportError):
        Importer().import_image(cv2.imencode(".png", image)[1].tobytes())
