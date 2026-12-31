from __future__ import annotations

from typing import Literal

from .board import Board
from .generator import Generator
from .hints import find_step

Level = Literal["easy", "medium", "hard"]


def level_of(board: Board) -> Level | None:
    """What it takes to solve the puzzle by the hints, or None if they cannot explain a step."""
    values = [board.get_value(*divmod(cell, 9)) for cell in range(81)]
    level: Level = "easy"
    while 0 in values:
        step = find_step(values)
        if not step:
            return None
        if "assumed" in step:
            level = "hard"
        elif len(step["reasons"]) > 1 and level == "easy":
            level = "medium"
        row, col = step["cell"]
        values[row * 9 + col] = step["value"]
    return level


def generate(level: Level) -> Board:
    """Most puzzles turn out easy. About one in 14 is medium and one in 7 is hard."""
    generator = Generator()
    while True:
        board = generator.generate()
        if level_of(board) == level:
            return board
