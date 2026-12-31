import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from api.main import app
from api.sudoku.board import Board
from api.sudoku.levels import level_of

client = TestClient(app, raise_server_exceptions=False)


def grid(first_cell=None):
    cells = [[{"value": "", "readOnly": False} for _ in range(9)] for _ in range(9)]
    if first_cell is not None:
        cells[0][0]["value"] = first_cell
    return cells


@pytest.mark.parametrize("value", ["5", 5])
def test_solve_fills_the_grid_around_a_typed_digit(value):
    response = client.post("/api/puzzle/solve", json={"grid": grid(value)})

    assert response.status_code == 200
    result = response.json()["result"]
    assert result[0][0]["value"] == 5
    assert all(sorted(cell["value"] for cell in row) == list(range(1, 10)) for row in result)


@pytest.mark.parametrize(
    "malformed",
    [
        [],
        grid()[:8],
        [row[:8] for row in grid()],
        grid("x"),
        grid(10),
        grid(-1),
    ],
    ids=["empty", "8 rows", "8 columns", "letter", "too high", "negative"],
)
def test_solve_rejects_a_malformed_grid(malformed):
    response = client.post("/api/puzzle/solve", json={"grid": malformed})

    assert response.status_code == 422


@pytest.mark.parametrize(
    "query, level", [("", "easy"), ("?level=easy", "easy"), ("?level=medium", "medium"), ("?level=hard", "hard")]
)
def test_a_puzzle_comes_in_the_requested_level(query, level):
    puzzle = client.get(f"/api/puzzle{query}").json()

    assert level_of(Board.from_array(puzzle)) == level


def test_an_unknown_level_is_rejected():
    assert client.get("/api/puzzle?level=impossible").status_code == 422


def test_hint_for_a_generated_puzzle_points_at_an_empty_cell():
    puzzle = client.get("/api/puzzle").json()

    response = client.post("/api/puzzle/hint", json={"grid": puzzle})

    assert response.status_code == 200
    row, col = response.json()["cell"]
    assert puzzle[row][col]["value"] == 0


def test_import_refuses_a_small_file_that_decodes_to_a_huge_image():
    huge = cv2.imencode(".png", np.zeros((12000, 12000), np.uint8))[1].tobytes()

    response = client.post("/api/puzzle/import", files={"image": ("photo.png", huge)})

    assert response.status_code == 200
    assert "too large" in response.json()["error"]


def test_photos_imported_at_the_same_time_are_all_read():
    photo = (Path(__file__).parent / "fixtures" / "newspaper-tilted.png").read_bytes()

    def scan(_):
        return client.post("/api/puzzle/import", files={"image": ("photo.png", photo)})

    expected = scan(0).json()
    assert expected["grid"]
    with ThreadPoolExecutor(6) as pool:
        responses = list(pool.map(scan, range(6)))

    assert [response.status_code for response in responses] == [200] * 6
    assert all(response.json() == expected for response in responses)


def test_import_asks_for_the_corners_only_when_it_finds_no_grid():
    blank = cv2.imencode(".png", np.full((300, 300), 255, np.uint8))[1].tobytes()

    no_grid = client.post("/api/puzzle/import", files={"image": ("photo.png", blank)}).json()
    no_image = client.post("/api/puzzle/import", files={"image": ("photo.png", b"text")}).json()

    assert no_grid["error"] and no_grid["needsCorners"]
    assert no_image["error"] and not no_image["needsCorners"]


def test_import_reads_the_same_grid_again_from_the_corners_it_returned():
    photo = (Path(__file__).parent / "fixtures" / "newspaper-tilted.png").read_bytes()

    def scan(**data):
        return client.post("/api/puzzle/import", files={"image": ("photo.png", photo)}, data=data).json()

    found = scan()
    assert all(0 <= share <= 1 for corner in found["corners"] for share in corner)
    again = scan(corners=json.dumps(found["corners"]))

    assert found["grid"] and again["grid"] == found["grid"]


@pytest.mark.parametrize("corners", ["text", "[[0, 0], [1, 1]]", "[[0, 0], [1, 0], [1, 1], [0, 7]]"])
def test_import_refuses_malformed_corners(corners):
    photo = (Path(__file__).parent / "fixtures" / "newspaper-tilted.png").read_bytes()

    response = client.post("/api/puzzle/import", files={"image": ("photo.png", photo)}, data={"corners": corners})

    assert response.status_code == 422


def test_import_explains_an_empty_upload():
    response = client.post("/api/puzzle/import", files={"image": ("photo.png", b"")})

    assert response.status_code == 200
    assert response.json()["error"]
