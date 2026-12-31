from pathlib import Path

import cv2
import numpy as np
import pytest

from api.sudoku.importer import Importer, SudokuImportError, plausibility
from api.sudoku.reader import Reading, read_cells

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
    return Importer().import_image((FIXTURES / photo).read_bytes()).grid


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


def test_reads_a_thin_typeface_as_printed_without_help_from_the_puzzle(monkeypatch):
    monkeypatch.setattr("api.sudoku.importer.recover_printed", lambda readings: set())

    digits = [cell for row in scan("thin-typeface.png") for cell in row if cell["value"]]

    assert all(cell["readOnly"] for cell in digits)


def test_locks_recovered_digits_but_asks_to_check_them(monkeypatch):
    pen_cell = 1
    monkeypatch.setattr("api.sudoku.importer.recover_printed", lambda readings: {pen_cell})

    cell = scan("half-filled.jpg")[0][pen_cell]

    assert cell["readOnly"]
    assert cell["uncertain"]


SCREENSHOT = PRINTED["thin-typeface.png"]
CELL = 60


def screenshot(margin=60, notes=(2, 5, 8)):
    """Draw the puzzle with pencil notes in every empty cell."""
    size = 2 * margin + 9 * CELL
    image = np.full((size, size), 250, np.uint8)
    for i in range(10):
        position, end, width = margin + i * CELL, margin + 9 * CELL, 3 if i % 3 == 0 else 1
        cv2.line(image, (margin, position), (end, position), 40, width)
        cv2.line(image, (position, margin), (position, end), 40, width)
    for r in range(9):
        for c in range(9):
            left, top = margin + c * CELL, margin + r * CELL
            if SCREENSHOT[r][c] != "0":
                draw_text(image, SCREENSHOT[r][c], (left + 18, top + 43), 1.2, 2)
                continue
            for note in notes:
                row, column = divmod(note - 1, 3)
                draw_text(image, str(note), (left + 6 + 18 * column, top + 18 + 18 * row), 0.45, 1)
    return image


def draw_text(image, text, position, scale, width):
    cv2.putText(image, text, position, cv2.FONT_HERSHEY_SIMPLEX, scale, 40, width, cv2.LINE_AA)


def import_image(image, corners=None):
    return Importer().import_image(cv2.imencode(".png", image)[1].tobytes(), corners)


def scan_image(image):
    return import_image(image).grid


def test_does_not_take_pencil_notes_for_digits():
    assert values(scan_image(screenshot())) == SCREENSHOT


def test_reads_a_dark_mode_screenshot():
    assert values(scan_image(255 - screenshot())) == SCREENSHOT


def test_reads_a_screenshot_cropped_to_the_grid():
    inside_the_frame = screenshot()[63:-63, 63:-63]

    assert values(scan_image(inside_the_frame)) == SCREENSHOT


def test_finds_a_grid_inside_a_larger_frame():
    image = screenshot(margin=150)
    cv2.rectangle(image, (20, 20), (820, 820), 40, 4)

    assert values(scan_image(image)) == SCREENSHOT


@pytest.mark.parametrize("quarter_turns", [0, 1])
def test_returns_the_photo_cut_and_turned_to_match_the_cells(quarter_turns):
    image = np.rot90(255 - screenshot(margin=150), quarter_turns)

    photo = cv2.imdecode(np.frombuffer(import_image(image).photo, np.uint8), cv2.IMREAD_GRAYSCALE)

    assert np.median(photo) < 50, "a dark mode screenshot stays dark"
    digits = "".join(str(reading.value) for reading in read_cells(255 - photo))
    assert digits == "".join(SCREENSHOT)


def test_returns_the_photo_in_color():
    image = cv2.cvtColor(screenshot(), cv2.COLOR_GRAY2BGR)
    image[..., 0] = 255  # a blue tint

    photo = cv2.imdecode(np.frombuffer(import_image(image).photo, np.uint8), cv2.IMREAD_COLOR)

    blue, _, red = photo[photo.shape[0] // 2 - 5].reshape(-1, 3).min(0)
    assert blue > red + 50


def test_stops_turning_a_puzzle_with_a_mistake_once_it_is_upright(monkeypatch):
    readings = []

    def count_and_read(grid):
        readings.append(read_cells(grid))
        return readings[-1]

    monkeypatch.setattr("api.sudoku.importer.read_cells", count_and_read)
    image = screenshot(notes=())
    draw_text(image, "5", (60 + 8 * CELL + 18, 60 + 43), 1.2, 2)  # the first row has a 5 already

    grid = scan_image(np.rot90(image, 3).copy())

    assert values(grid) == ["005007635", *SCREENSHOT[1:]]
    # Two turns to find the right one, one reading for each of the other seven candidates,
    # and one with the corners aligned
    assert len(readings) <= 10


def test_a_cutout_that_is_hardly_a_sudoku_does_not_decide_the_rotation(monkeypatch):
    # Upside down it has just enough digits, and in two rotations it has too few to count
    readings = [partly_read(16, 0.89), partly_read(16, 0.85), partly_read(17, 0.85), partly_read(17, 0.7)]
    monkeypatch.setattr(
        "api.sudoku.importer.read_cells", lambda grid: readings.pop(0) if readings else read_cells(grid),
    )
    corners = np.array([(60, 60), (60 + 9 * CELL, 60), (60 + 9 * CELL, 60 + 9 * CELL), (60, 60 + 9 * CELL)], np.float32)
    monkeypatch.setattr("api.sudoku.importer.find_grids", lambda gray: [corners, corners])

    assert values(scan_image(screenshot())) == SCREENSHOT


def test_reads_the_grid_between_the_given_corners():
    other = screenshot(notes=())
    draw_text(other, "4", (60 + 18, 60 + 43), 1.2, 2)
    height, width = other.shape
    page = np.hstack([screenshot(notes=()), other])
    left, right = (width + 60) / (2 * width), (2 * width - 60) / (2 * width)
    top, bottom = 60 / height, (height - 60) / height
    corners = [(right, bottom), (left, top), (right, top), (left, bottom)]  # in any order

    scan = import_image(page, corners)

    assert values(scan.grid) == ["405007630", *SCREENSHOT[1:]]
    np.testing.assert_allclose(
        scan.corners, [(left, top), (right, top), (right, bottom), (left, bottom)], atol=0.001,
    )


def test_does_not_switch_to_a_flawless_puzzle_next_to_one_with_a_mistake():
    main = screenshot(notes=())
    draw_text(main, "5", (60 + 8 * CELL + 18, 60 + 43), 1.2, 2)  # the first row has a 5 already
    other = cv2.resize(screenshot(notes=()), None, fx=0.8, fy=0.8, interpolation=cv2.INTER_AREA)
    page = np.full((main.shape[0], main.shape[1] + other.shape[1]), 250, np.uint8)
    page[:, :main.shape[1]] = main
    page[:other.shape[0], main.shape[1]:] = other

    assert values(scan_image(page)) == ["005007635", *SCREENSHOT[1:]]


def test_reads_a_grid_that_shares_its_frame_with_a_toolbar():
    grid = screenshot(margin=0)
    framed = np.vstack([grid, np.full((40, grid.shape[1]), 40, np.uint8)])

    image = cv2.copyMakeBorder(framed, 60, 60, 60, 60, cv2.BORDER_CONSTANT, value=250)

    assert values(scan_image(image)) == SCREENSHOT


def partly_read(digits, confidence):
    solution = [(row * 3 + row // 3 + column) % 9 + 1 for row in range(9) for column in range(9)]
    return [Reading(value if cell < digits else 0, 0.0, confidence) for cell, value in enumerate(solution)]


def test_a_full_grid_beats_a_clearer_cutout_with_few_digits():
    assert plausibility(partly_read(50, confidence=0.85)) > plausibility(partly_read(18, confidence=0.9))


def test_tells_where_it_found_the_grid():
    image = screenshot(margin=100)
    near, far = 100 / len(image), 1 - 100 / len(image)

    corners = import_image(image).corners

    np.testing.assert_allclose(corners, [(near, near), (far, near), (far, far), (near, far)], atol=0.01)


@pytest.mark.parametrize("corners", [
    [(0.1, 0.1), (0.1, 0.1), (0.9, 0.9), (0.1, 0.9)],
    [(0.1, 0.1), (0.5, 0.5), (0.9, 0.9), (0.1, 0.9)],
])
def test_rejects_corners_that_span_no_square(corners):
    with pytest.raises(SudokuImportError, match="corners"):
        import_image(screenshot(), corners)


def test_reads_a_dim_photo_as_dark_on_light():
    dim = (screenshot() * 0.3).astype(np.uint8)

    assert values(scan_image(dim)) == SCREENSHOT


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
