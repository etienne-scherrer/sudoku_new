import random

import pytest

from api.sudoku.board import Board
from api.sudoku.generator import Generator
from api.sudoku.hints import UNITS, UNITS_OF, find_hint, find_step
from api.sudoku.solver import Solver

PUZZLE = [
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
SOLUTION = [
    "534678912",
    "672195348",
    "198342567",
    "859761423",
    "426853791",
    "713924856",
    "961537284",
    "287419635",
    "345286179",
]
EMPTY_ROW = "000000000"


def printed(rows):
    return Board([[{"value": int(v), "readOnly": v != "0"} for v in row] for row in rows])


def values(rows):
    return [int(v) for row in rows for v in row]


def test_a_cell_with_one_digit_left():
    # 1 to 3 in the row, 4 to 6 in the column, 7 and 8 in the box
    step = find_step(
        values(["000123000", "070000000", "008000000", "400000000", "500000000", "600000000"] + [EMPTY_ROW] * 3)
    )

    assert (step["cell"], step["value"]) == ([0, 0], 9)
    assert len(step["reasons"]) == 1


def test_a_digit_with_one_cell_left_in_a_unit():
    step = find_step(values(["120000000", "000500000", "000000500"] + [EMPTY_ROW] * 6))

    assert (step["cell"], step["value"]) == ([0, 2], 5)
    assert step["area"]["name"] == "the top left box"
    assert len(step["reasons"]) == 1


def test_a_digit_confined_to_one_line_of_a_box():
    # The 5 of the top left box must be in row 1, so the top middle box has it in row 2.
    step = find_step(values([EMPTY_ROW, "123460000", "789123000"] + [EMPTY_ROW] * 6))

    assert (step["cell"], step["value"]) == ([1, 5], 5)
    assert len(step["reasons"]) == 2
    assert "5 fits only in" in step["reasons"][0]["text"]


def test_two_cells_that_share_two_digits():
    # Columns 1 and 2 of row 1 hold 1 and 2, which leaves 3 for column 4.
    step = find_step(values(["004056700", "890000000", "300890000"] + [EMPTY_ROW] * 6))

    assert (step["cell"], step["value"]) == ([0, 3], 3)
    assert len(step["reasons"]) == 2
    assert " and " in step["reasons"][0]["text"]


def test_the_reason_for_a_plain_single_does_not_give_the_digit_away():
    hint = find_hint(printed(PUZZLE))

    assert hint["kind"] == "step"
    assert len(hint["reasons"]) == 1
    row, col = hint["cell"]
    assert hint["value"] == int(SOLUTION[row][col])
    assert str(hint["value"]) not in hint["reasons"][0]["text"].replace(hint["area"]["name"], "")


def test_a_wrong_handwritten_digit_is_reported_instead_of_a_step():
    board = printed(PUZZLE)
    board.set_value(0, 2, 4)
    board.set_value(0, 3, 2)

    assert find_hint(board) == {"kind": "mistake", "cells": [[0, 3]]}


@pytest.mark.parametrize("row, col, value", [(0, 0, 3), (0, 0, 1), (0, 0, 0)], ids=["conflict", "wrong", "missed"])
def test_printed_digits_without_a_single_solution_mean_a_misread(row, col, value):
    rows = ["000070000"] + PUZZLE[1:] if value == 0 else [str(value) + PUZZLE[0][1:]] + PUZZLE[1:]

    assert find_hint(printed(rows)) == {"kind": "misread"}


def test_a_full_correct_grid_needs_no_hint():
    board = printed(PUZZLE)
    for row in range(9):
        for col in range(9):
            board.set_value(row, col, int(SOLUTION[row][col]))

    assert find_hint(board) == {"kind": "solved"}


def options(grid, cell):
    """What a player can still write into a cell, worked out apart from the hints."""
    if grid[cell]:
        return {grid[cell]}
    return set(range(1, 10)) - {grid[other] for unit in UNITS_OF[cell] for other in unit.cells}


def places(grid, unit, digit):
    return [cell for cell in unit.cells if digit in options(grid, cell)]


def assert_what_if_holds(grid, step):
    """Replay the assumption: every digit must be forced, and the end impossible."""
    grid = list(grid)
    for i, assumed in enumerate(step["assumed"]):
        row, col = assumed["cell"]
        cell, digit = row * 9 + col, assumed["value"]
        assert digit in options(grid, cell)
        assert (
            i == 0
            or options(grid, cell) == {digit}
            or any(places(grid, unit, digit) == [cell] for unit in UNITS_OF[cell])
        )
        grid[cell] = digit

    clash = [row * 9 + col for row, col in step["clash"]]
    if len(clash) == 1:
        assert not options(grid, clash[0])
    else:
        unit = next(unit for unit in UNITS if list(unit.cells) == clash)
        assert any(not places(grid, unit, digit) for digit in range(1, 10))


def test_a_digit_that_leads_to_a_contradiction_is_ruled_out():
    grid = values(
        [
            "690000073",
            "084030006",
            "310000800",
            "230700065",
            "040003000",
            "160005340",
            "823501090",
            "971300000",
            "456879030",
        ]
    )

    step = find_step(grid)

    assert_what_if_holds(grid, step)
    # The cell holds one of two digits, so ruling out the assumed one leaves the answer
    first = step["assumed"][0]
    assert first["cell"] == step["cell"]
    row, col = step["cell"]
    assert options(grid, row * 9 + col) == {first["value"], step["value"]}


def test_every_step_of_a_generated_puzzle_can_be_explained():
    random.seed(20261231)
    replayed = 0
    for _ in range(60):
        board = Generator().generate()
        grid = [board.get_value(*divmod(cell, 9)) for cell in range(81)]
        Solver().solve(board)
        while 0 in grid:
            step = find_step(grid)
            assert step, f"no explanation for {grid}"
            row, col = step["cell"]
            assert step["value"] == board.get_value(row, col)
            # With more reasons, the assumption also builds on what those rule out
            if "assumed" in step and len(step["reasons"]) == 1:
                assert_what_if_holds(grid, step)
                replayed += 1
            grid[row * 9 + col] = step["value"]
    assert replayed


def test_a_puzzle_beyond_these_techniques_still_offers_a_correct_digit():
    # "Golden Nugget", known to resist every basic technique
    board = printed(
        [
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
    )
    solution = Board.from_array(board.to_array())
    Solver().solve(solution)

    hint = find_hint(board)

    assert hint["kind"] == "step"
    assert "contradiction" in hint["reasons"][0]["text"]
    assert hint["value"] == solution.get_value(*hint["cell"])


def test_following_the_hints_solves_generated_puzzles():
    random.seed(20261229)
    for _ in range(15):
        board = Generator().generate()
        solution = Board.from_array(board.to_array())
        Solver().solve(solution)

        while (hint := find_hint(board))["kind"] != "solved":
            row, col = hint["cell"]
            assert board.get_value(row, col) == 0
            assert hint["value"] == solution.get_value(row, col)
            board.set_value(row, col, hint["value"])
