from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations

from .board import Board
from .solver import Solver

DIGITS = range(1, 10)
_BOX_NAMES = [
    "top left",
    "top middle",
    "top right",
    "middle left",
    "center",
    "middle right",
    "bottom left",
    "bottom middle",
    "bottom right",
]


@dataclass(frozen=True)
class Unit:
    name: str
    cells: tuple[int, ...]


def _box_of(cell: int) -> int:
    return cell // 27 * 3 + cell % 9 // 3


# Boxes come first: a digit missing in a box is the easiest to spot on paper.
UNITS = (
    [Unit(f"the {name} box", tuple(c for c in range(81) if _box_of(c) == i)) for i, name in enumerate(_BOX_NAMES)]
    + [Unit(f"row {i + 1}", tuple(range(i * 9, i * 9 + 9))) for i in range(9)]
    + [Unit(f"column {i + 1}", tuple(range(i, 81, 9))) for i in range(9)]
)
UNITS_OF = [[unit for unit in UNITS if cell in unit.cells] for cell in range(81)]

Candidates = list[set[int]]
Exclusions = frozenset[tuple[int, int]]  # (cell, digit) pairs that are ruled out


@dataclass(frozen=True)
class Single:
    cell: int
    digit: int
    unit: Unit
    text: str
    needs: Exclusions


@dataclass(frozen=True)
class Elimination:
    unit: Unit
    cells: tuple[int, ...]
    text: str
    needs: Exclusions
    removes: Exclusions


def find_hint(board: Board) -> dict:
    printed = Board.empty()
    for row in range(9):
        for col in range(9):
            if board.is_read_only(row, col):
                printed.set_value(row, col, board.get_value(row, col))
    solver = Solver()
    if solver.count_solutions(printed) != 1:
        return {"kind": "misread"}
    solver.solve(printed)

    values = [board.get_value(*divmod(cell, 9)) for cell in range(81)]
    solution = [printed.get_value(*divmod(cell, 9)) for cell in range(81)]
    wrong = [cell for cell in range(81) if values[cell] not in (0, solution[cell])]
    if wrong:
        return {"kind": "mistake", "cells": _positions(wrong)}
    if 0 not in values:
        return {"kind": "solved"}

    step = find_step(values)
    if step:
        return {"kind": "step", **step}
    candidates = _candidates(values)
    cell = min((c for c in range(81) if not values[c]), key=lambda c: len(candidates[c]))
    return {"kind": "stuck", "cell": list(divmod(cell, 9)), "value": solution[cell]}


def find_step(values: list[int]) -> dict | None:
    """The easiest next digit, with the eliminations that lead to it."""
    base = _candidates(values)
    candidates = [set(options) for options in base]
    chain: list[Elimination] = []

    single = _easiest_single(candidates, values)
    while not single:
        eliminations = _eliminations(candidates)
        if not eliminations:
            return None
        for elimination in eliminations:
            single = _easiest_single(_without(candidates, elimination), values)
            if single:
                chain.append(elimination)
                break
        else:
            for elimination in eliminations:
                candidates = _without(candidates, elimination)
            chain += eliminations

    chain = _relevant(chain, single, base)
    return {
        "area": _area(chain[0].unit if chain else single.unit),
        "reasons": [{"text": e.text, "cells": _positions(e.cells)} for e in chain]
        + [{"text": single.text, "cells": []}],
        "cell": list(divmod(single.cell, 9)),
        "value": single.digit,
    }


def _candidates(values: list[int]) -> Candidates:
    return [
        set() if values[cell] else set(DIGITS) - {values[c] for unit in UNITS_OF[cell] for c in unit.cells}
        for cell in range(81)
    ]


def _easiest_single(candidates: Candidates, values: list[int]) -> Single | None:
    def empty_cells(unit: Unit) -> int:
        return sum(1 for cell in unit.cells if not values[cell])

    naked = []
    for cell, options in enumerate(candidates):
        if len(options) == 1:
            digit = next(iter(options))
            naked.append(
                Single(
                    cell,
                    digit,
                    min(UNITS_OF[cell], key=empty_cells),
                    "Only one digit is left for the outlined cell.",
                    frozenset((cell, d) for d in DIGITS if d != digit),
                )
            )
    if naked:
        return min(naked, key=lambda single: empty_cells(single.unit))

    for unit in UNITS:
        for digit in DIGITS:
            places = _places(candidates, unit, digit)
            if len(places) == 1:
                return Single(
                    places[0],
                    digit,
                    unit,
                    f"One of the digits missing in {unit.name} fits only in the outlined cell.",
                    _absent(unit, places, digit),
                )
    return None


def _eliminations(candidates: Candidates) -> list[Elimination]:
    found = [
        *_locked_candidates(candidates),
        *_naked_pairs(candidates),
        *_hidden_pairs(candidates),
    ]
    return [elimination for elimination in found if elimination.removes]


def _locked_candidates(candidates: Candidates):
    for unit in UNITS:
        for digit in DIGITS:
            places = _places(candidates, unit, digit)
            if not places:
                continue
            for other in UNITS_OF[places[0]]:
                if other is unit or not set(places) <= set(other.cells):
                    continue
                yield Elimination(
                    unit,
                    places,
                    f"In {unit.name}, {digit} fits only in {other.name}. "
                    f"That rules out {digit} in the rest of {other.name}.",
                    _absent(unit, places, digit),
                    frozenset((c, digit) for c in other.cells if c not in unit.cells and digit in candidates[c]),
                )


def _naked_pairs(candidates: Candidates):
    for unit in UNITS:
        for pair in combinations((c for c in unit.cells if len(candidates[c]) == 2), 2):
            digits = candidates[pair[0]]
            if candidates[pair[1]] != digits:
                continue
            low, high = sorted(digits)
            yield Elimination(
                unit,
                pair,
                f"Two cells in {unit.name} can only hold {low} and {high}. "
                f"That rules out both in the rest of {unit.name}.",
                frozenset((c, d) for c in pair for d in DIGITS if d not in digits),
                frozenset((c, d) for c in unit.cells if c not in pair for d in digits & candidates[c]),
            )


def _hidden_pairs(candidates: Candidates):
    for unit in UNITS:
        places = {digit: _places(candidates, unit, digit) for digit in DIGITS}
        for low, high in combinations((d for d in DIGITS if len(places[d]) == 2), 2):
            pair = places[low]
            if places[high] != pair:
                continue
            yield Elimination(
                unit,
                pair,
                f"In {unit.name}, {low} and {high} fit only in the same two cells. "
                "That rules out every other digit there.",
                _absent(unit, pair, low) | _absent(unit, pair, high),
                frozenset((c, d) for c in pair for d in candidates[c] - {low, high}),
            )


def _relevant(chain: list[Elimination], single: Single, base: Candidates) -> list[Elimination]:
    """Drop the eliminations the single does not depend on, so that the hint stays short."""

    def open_needs(needs: Exclusions) -> set[tuple[int, int]]:
        return {(cell, digit) for cell, digit in needs if digit in base[cell]}

    missing = open_needs(single.needs)
    relevant = []
    for elimination in reversed(chain):
        if missing & elimination.removes:
            missing = (missing - elimination.removes) | open_needs(elimination.needs)
            relevant.append(elimination)
    return relevant[::-1]


def _without(candidates: Candidates, elimination: Elimination) -> Candidates:
    remaining = [set(options) for options in candidates]
    for cell, digit in elimination.removes:
        remaining[cell].discard(digit)
    return remaining


def _places(candidates: Candidates, unit: Unit, digit: int) -> tuple[int, ...]:
    return tuple(cell for cell in unit.cells if digit in candidates[cell])


def _absent(unit: Unit, places: tuple[int, ...], digit: int) -> Exclusions:
    return frozenset((cell, digit) for cell in unit.cells if cell not in places)


def _area(unit: Unit) -> dict:
    return {"name": unit.name, "cells": _positions(unit.cells)}


def _positions(cells) -> list[list[int]]:
    return [list(divmod(cell, 9)) for cell in cells]
