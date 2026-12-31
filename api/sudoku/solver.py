from __future__ import annotations

from .board import Board

_UNITS = (
    [[row * 9 + col for col in range(9)] for row in range(9)]
    + [[row * 9 + col for row in range(9)] for col in range(9)]
    + [[(box // 3 * 3 + i // 3) * 9 + box % 3 * 3 + i % 3 for i in range(9)] for box in range(9)]
)
_PEERS = [{peer for unit in _UNITS if cell in unit for peer in unit} - {cell} for cell in range(81)]
_ALL_DIGITS = frozenset(range(1, 10))


class Solver:
    def solve(self, board: Board) -> bool:
        solutions = self._find_solutions(board, limit=1)
        if not solutions:
            return False
        for cell, value in enumerate(solutions[0]):
            board.set_value(*divmod(cell, 9), value)
        return True

    def validate(self, board: Board) -> bool:
        for row in range(9):
            for col in range(9):
                num = board.get_value(row, col)
                if num == 0:
                    continue
                board.set_value(row, col, 0)
                safe = board.is_safe(row, col, num)
                board.set_value(row, col, num)
                if not safe:
                    return False
        return True

    def count_solutions(self, board: Board, limit: int = 2) -> int:
        """Count solutions up to `limit`. Returns as soon as limit is reached."""
        return len(self._find_solutions(board, limit))

    def _find_solutions(self, board: Board, limit: int) -> list[list[int]]:
        if not self.validate(board):
            return []
        values = [board.get_value(*divmod(cell, 9)) for cell in range(81)]
        options = {
            cell: _ALL_DIGITS - {values[peer] for peer in _PEERS[cell]}
            for cell in range(81) if not values[cell]
        }
        solutions: list[list[int]] = []
        _search(values, options, limit, solutions)
        return solutions


def _search(values: list[int], options: dict[int, frozenset[int]], limit: int, solutions: list[list[int]]) -> None:
    if not options:
        solutions.append(values)
        return
    for cell, digit in _fewest_moves(options):
        filled = values.copy()
        filled[cell] = digit
        remaining = {
            other: digits - {digit} if other in _PEERS[cell] else digits
            for other, digits in options.items() if other != cell
        }
        _search(filled, remaining, limit, solutions)
        if len(solutions) == limit:
            return


def _fewest_moves(options: dict[int, frozenset[int]]) -> list[tuple[int, int]]:
    """Return the moves for the cell with the fewest digits, or for the digit with the fewest places.

    Looking at the places too shows dead ends early, which hard puzzles are full of.
    """
    cell = min(options, key=lambda candidate: len(options[candidate]))
    best = [(cell, digit) for digit in options[cell]]
    if len(best) <= 1:
        return best
    for unit in _UNITS:
        places: dict[int, list[int]] = {}
        for cell in unit:
            for digit in options.get(cell, ()):
                places.setdefault(digit, []).append(cell)
        if len(places) < sum(cell in options for cell in unit):
            return []
        for digit, cells in places.items():
            if len(cells) < len(best):
                best = [(cell, digit) for cell in cells]
    return best
