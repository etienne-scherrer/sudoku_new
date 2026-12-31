import random

import pytest

from api.sudoku.board import Board
from api.sudoku.levels import generate, level_of


def board(rows):
    return Board([[{"value": int(v), "readOnly": v != "0"} for v in row] for row in rows])


def test_a_puzzle_that_needs_only_singles_is_easy():
    rows = [
        "530070000",
        "600195000",
        "098000060",
        "800060003",
        "400803001",
        "700020006",
        "060000280",
        "000419005",
        "000080079",
    ]

    assert level_of(board(rows)) == "easy"


def test_a_puzzle_that_also_needs_eliminations_is_medium():
    rows = [
        "007050900",
        "400007006",
        "061000072",
        "900700060",
        "002600100",
        "004091080",
        "200410030",
        "800002700",
        "105300000",
    ]

    assert level_of(board(rows)) == "medium"


def test_a_puzzle_that_needs_an_assumption_is_hard():
    rows = [
        "510000030",
        "370000000",
        "804057000",
        "600410000",
        "003280750",
        "208000009",
        "000100000",
        "030760801",
        "720000004",
    ]

    assert level_of(board(rows)) == "hard"


def test_a_puzzle_with_a_step_that_cannot_be_explained_has_no_level():
    # "Golden Nugget"
    rows = [
        "000000039",
        "000001005",
        "003050800",
        "008090006",
        "070002000",
        "100400000",
        "009080050",
        "020000600",
        "400700000",
    ]

    assert level_of(board(rows)) is None


@pytest.mark.parametrize("level", ["easy", "medium", "hard"])
def test_a_generated_puzzle_has_the_requested_level(level):
    random.seed(20261231)

    assert [level_of(generate(level)) for _ in range(3)] == [level] * 3


def test_finding_the_level_leaves_the_puzzle_unsolved():
    puzzle = generate("easy")
    before = puzzle.to_array()

    level_of(puzzle)

    assert puzzle.to_array() == before
