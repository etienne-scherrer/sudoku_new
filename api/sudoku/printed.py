from __future__ import annotations

from .board import Board
from .reader import Reading
from .solver import Solver


def recover_printed(readings: list[Reading]) -> set[int]:
    """Return the cells that were taken for handwriting but have to be printed.

    The model takes the digits of some typefaces for handwriting, with scores as
    high as for a real pen, so no threshold separates the two. The puzzle does:
    its printed digits have exactly one solution.
    """
    printed = {cell for cell, reading in enumerate(readings) if reading.value and not reading.handwritten}
    least_certain_first = sorted(
        (cell for cell, reading in enumerate(readings) if reading.handwritten),
        key=lambda cell: readings[cell].handwriting,
    )

    recovered: set[int] = set()
    # Starts with every digit, because counting solutions is slow on a sparse board
    for size in range(len(least_certain_first), -1, -1):
        candidates = set(least_certain_first[:size])
        solutions = _count_solutions(readings, printed | candidates)
        if solutions > 1:
            break
        if solutions == 1:
            recovered = candidates
    return recovered


def _count_solutions(readings: list[Reading], cells: set[int]) -> int:
    board = Board.empty()
    for cell in cells:
        board.set_value(*divmod(cell, 9), readings[cell].value)
    return Solver().count_solutions(board)
