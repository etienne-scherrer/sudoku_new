from __future__ import annotations

from .board import Board
from .reader import Reading
from .solver import Solver

UNCERTAIN_BELOW = 0.8


def find_doubtful(readings: list[Reading], recovered: set[int]) -> set[int]:
    """Return the cells that a person should compare with the photo.

    The model is sometimes sure of a wrong digit and often unsure of a right one.
    The solution of the printed digits settles both for the digits filled in by hand.
    """
    unclear = {cell for cell, reading in enumerate(readings) if reading.confidence < UNCERTAIN_BELOW}
    pen = {cell for cell, reading in enumerate(readings) if reading.handwritten} - recovered
    printed = {cell for cell, reading in enumerate(readings) if reading.value} - pen

    solution = _solve(readings, printed)
    if solution is None:
        return unclear | recovered | _rule_breakers(readings)
    contradicted = {cell for cell in pen if readings[cell].value != solution[cell]}
    return (unclear - pen) | contradicted | recovered


def _solve(readings: list[Reading], cells: set[int]) -> list[int] | None:
    board = Board.empty()
    for cell in cells:
        board.set_value(*divmod(cell, 9), readings[cell].value)
    if Solver().count_solutions(board) != 1:
        return None
    Solver().solve(board)
    return [board.get_value(*divmod(cell, 9)) for cell in range(81)]


def _rule_breakers(readings: list[Reading]) -> set[int]:
    """Return the digits that appear again in their row, column or box."""
    def units(cell: int) -> tuple:
        row, column = divmod(cell, 9)
        return ("row", row), ("column", column), ("box", row // 3, column // 3)

    seen: dict[tuple, list[int]] = {}
    for cell, reading in enumerate(readings):
        for unit in units(cell) if reading.value else ():
            seen.setdefault((unit, reading.value), []).append(cell)
    return {cell for cells in seen.values() if len(cells) > 1 for cell in cells}
