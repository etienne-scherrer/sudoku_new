import pytest
from fastapi.testclient import TestClient

from api.main import app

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


def test_hint_for_a_generated_puzzle_points_at_an_empty_cell():
    puzzle = client.get("/api/puzzle").json()

    response = client.post("/api/puzzle/hint", json={"grid": puzzle})

    assert response.status_code == 200
    row, col = response.json()["cell"]
    assert puzzle[row][col]["value"] == 0


def test_import_explains_an_empty_upload():
    response = client.post("/api/puzzle/import", files={"image": ("photo.png", b"")})

    assert response.status_code == 200
    assert response.json()["error"]
