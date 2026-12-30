from api.sudoku.printed import recover_printed
from api.sudoku.reader import Reading

# Has a single solution, and loses it without any one of the three cells below.
PUZZLE = "005007630609040000200018095104000000028000910000000708760830009000090306043700800"
NEEDED = {2, 22, 58}
EMPTY_CELL = 0  # its solution is 4


def readings(handwriting, puzzle=PUZZLE):
    """Read the puzzle with the given cells taken for handwriting, as {cell: score}."""
    return [Reading(int(digit), handwriting.get(cell, 0.0), 1.0) for cell, digit in enumerate(puzzle)]


def with_digit(cell, digit):
    return PUZZLE[:cell] + str(digit) + PUZZLE[cell + 1:]


def test_recovers_printed_digits_the_puzzle_cannot_do_without():
    assert recover_printed(readings({2: 0.89, 22: 0.9999, 58: 0.64})) == NEEDED


def test_leaves_handwriting_alone_when_the_printed_digits_are_enough():
    assert recover_printed(readings({EMPTY_CELL: 0.6}, with_digit(EMPTY_CELL, 4))) == set()


def test_takes_the_least_certain_handwriting_first():
    scan = readings({2: 0.7, EMPTY_CELL: 0.99}, with_digit(EMPTY_CELL, 4))

    assert recover_printed(scan) == {2}


def test_recovers_nothing_when_no_choice_leads_to_a_single_solution():
    without_a_needed_digit = with_digit(22, 0)

    assert recover_printed(readings({2: 0.7}, without_a_needed_digit)) == set()


def test_recovers_nothing_when_the_printed_digits_contradict_each_other():
    two_fives_in_the_first_row = with_digit(EMPTY_CELL, 5)

    assert recover_printed(readings({58: 0.7}, two_fives_in_the_first_row)) == set()
