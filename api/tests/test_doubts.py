from api.sudoku.doubts import find_doubtful
from api.sudoku.reader import Reading

PUZZLE = "530070000600195000098000060800060003400803001700020006060000280000419005000080079"
SOLUTION = "534678912672195348198342567859761423426853791713924856961537284287419635345286179"
PEN = 2  # an empty cell of the puzzle, where the solution has a 4


def readings(puzzle=PUZZLE, pen=None):
    """Read the puzzle as printed and without a doubt. `pen` maps cells to (value, confidence)."""
    result = [Reading(int(digit), 0.0, 1.0) for digit in puzzle]
    for cell, (value, confidence) in (pen or {}).items():
        result[cell] = Reading(value, 1.0, confidence)
    return result


def test_doubts_a_confident_pen_digit_that_contradicts_the_solution():
    assert find_doubtful(readings(pen={PEN: (1, 0.99)}), recovered=set()) == {PEN}


def test_trusts_an_unclear_pen_digit_that_the_solution_confirms():
    assert find_doubtful(readings(pen={PEN: (4, 0.5)}), recovered=set()) == set()


def test_doubts_an_unclear_empty_cell():
    assert find_doubtful(readings(pen={PEN: (0, 0.5)}), recovered=set()) == {PEN}


def test_doubts_every_digit_that_breaks_a_rule_when_there_is_no_solution():
    second_five = 8  # in the same row as the printed 5 in the first cell
    puzzle = PUZZLE[:second_five] + "5" + PUZZLE[second_five + 1:]

    # Cell 71 holds the printed 5 of the same column
    assert find_doubtful(readings(puzzle), recovered=set()) == {0, second_five, 71}


def test_keeps_the_doubt_when_the_puzzle_has_several_solutions():
    few_digits = PUZZLE[:27] + "0" * 54

    assert find_doubtful(readings(few_digits, pen={PEN: (4, 0.5)}), recovered=set()) == {PEN}


def test_asks_to_check_the_digits_that_were_recovered_as_printed():
    pen = {cell: (int(SOLUTION[cell]), 1.0) for cell in (0, 1)}

    assert find_doubtful(readings(pen=pen), recovered={0, 1}) == {0, 1}
