from __future__ import annotations

from collections import deque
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
PEERS_OF = [{c for unit in UNITS_OF[cell] for c in unit.cells} - {cell} for cell in range(81)]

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


@dataclass(frozen=True)
class Assumption:
    """A digit to try in `cell`. If it turns out wrong, `value` belongs in `target`."""

    cell: int
    digit: int
    target: int
    value: int
    unit: Unit
    needs: Exclusions

    @property
    def in_target(self) -> bool:
        return self.cell == self.target


@dataclass(frozen=True)
class Contradiction:
    steps: tuple[tuple[int, int], ...]  # the assumed digit and those that follow from it
    clash: tuple[int, ...]
    text: str  # what is missing in the end, as in "no digit for the red cell"
    needs: Exclusions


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

    # Only the hardest puzzles get here. They take assumptions within assumptions, but
    # with a single solution every other digit is bound to fail.
    candidates = _candidates(values)
    cell = min((c for c in range(81) if not values[c]), key=lambda c: len(candidates[c]))
    text = "Every other digit in the outlined cell leads to a contradiction, but the proof is too long to show here."
    return {
        "kind": "step",
        "area": _area(_fullest_unit(cell, values)),
        "reasons": [{"text": text, "cells": []}],
        "cell": list(divmod(cell, 9)),
        "value": solution[cell],
    }


def find_step(values: list[int]) -> dict | None:
    """The easiest next digit, with the reasons that lead to it."""
    base = _candidates(values)
    candidates = [set(options) for options in base]
    chain: list[Elimination] = []

    single = _easiest_single(candidates, values)
    while not single:
        eliminations = _eliminations(candidates)
        if not eliminations:
            return _what_if(values, base, candidates, chain)
        for elimination in eliminations:
            single = _easiest_single(_without(candidates, elimination), values)
            if single:
                chain.append(elimination)
                break
        else:
            for elimination in eliminations:
                candidates = _without(candidates, elimination)
            chain += eliminations

    return _step(_relevant(chain, single.needs, base), single.unit, single.text, single.cell, single.digit)


def _step(chain: list[Elimination], unit: Unit, text: str, cell: int, digit: int) -> dict:
    return {
        "area": _area(chain[0].unit if chain else unit),
        "reasons": [{"text": e.text, "cells": _positions(e.cells)} for e in chain] + [{"text": text, "cells": []}],
        "cell": list(divmod(cell, 9)),
        "value": digit,
    }


def _what_if(
    values: list[int], base: Candidates, candidates: Candidates, chain: list[Elimination]
) -> dict | None:
    """The shortest proof that a digit is wrong because of what would follow from it."""
    best = None
    # The plain candidates come first: a proof that needs no eliminations is easier to follow
    for options, eliminations in ((base, []), (candidates, chain)):
        for assumption in _assumptions(options, values):
            contradiction = _contradiction(options, values, assumption)
            if not contradiction:
                continue
            reasons = _relevant(eliminations, assumption.needs | contradiction.needs, base)
            length = (len(contradiction.steps) + len(reasons), not assumption.in_target)
            if best is None or length < best[0]:
                best = (length, assumption, contradiction, reasons)
    if best is None:
        return None

    _, assumption, contradiction, reasons = best
    return {
        **_step(
            reasons,
            assumption.unit,
            _what_if_text(assumption, contradiction),
            assumption.target,
            assumption.value,
        ),
        "assumed": [{"cell": list(divmod(cell, 9)), "value": digit} for cell, digit in contradiction.steps],
        "clash": _positions(contradiction.clash),
    }


def _what_if_text(assumption: Assumption, contradiction: Contradiction) -> str:
    follow = {1: "that would leave", 2: "the second red digit would follow and leave"}.get(
        len(contradiction.steps), "the other red digits would follow and leave"
    )
    if assumption.in_target:
        return (
            f"If the outlined cell were {_a(assumption.digit)}, {follow} {contradiction.text}. "
            "So only one digit is left."
        )
    return (
        f"In {assumption.unit.name}, {assumption.digit} fits only in the outlined cell and in one other. "
        f"There, {follow} {contradiction.text}."
    )


def _a(digit: int) -> str:
    return f"an {digit}" if digit == 8 else f"a {digit}"


def _assumptions(candidates: Candidates, values: list[int]):
    for cell, options in enumerate(candidates):
        if len(options) == 2:
            low, high = sorted(options)
            needs = frozenset((cell, d) for d in DIGITS if d not in options)
            unit = _fullest_unit(cell, values)
            yield Assumption(cell, low, cell, high, unit, needs)
            yield Assumption(cell, high, cell, low, unit, needs)
    for unit in UNITS:
        for digit in DIGITS:
            places = _places(candidates, unit, digit)
            if len(places) == 2:
                needs = _absent(unit, places, digit)
                yield Assumption(places[0], digit, places[1], digit, unit, needs)
                yield Assumption(places[1], digit, places[0], digit, unit, needs)


def _contradiction(candidates: Candidates, values: list[int], assumption: Assumption) -> Contradiction | None:
    """Fill in what the assumption forces, by singles alone, until a cell or a digit has no way out."""
    options = [{values[cell]} if values[cell] else set(candidates[cell]) for cell in range(81)]
    steps: list[tuple[int, int, Exclusions]] = []
    ruled_out_by: dict[tuple[int, int], int] = {}

    queue = deque([(assumption.cell, assumption.digit, frozenset())])
    reached = {cell for cell in range(81) if values[cell]} | {assumption.cell}
    while queue:
        cell, digit, needs = queue.popleft()
        gone = [(cell, d) for d in options[cell] if d != digit]
        gone += [(c, digit) for c in PEERS_OF[cell] if digit in options[c]]
        for c, d in gone:
            options[c].discard(d)
            ruled_out_by[c, d] = len(steps)
        steps.append((cell, digit, needs))

        found = []
        for c, d in gone:
            if not options[c]:
                needs = frozenset((c, other) for other in DIGITS)
                found.append(_traced(steps, ruled_out_by, (c,), "no digit for the red cell", needs))
            elif len(options[c]) == 1 and c not in reached:
                last = next(iter(options[c]))
                queue.append((c, last, frozenset((c, other) for other in DIGITS if other != last)))
                reached.add(c)
            for unit in UNITS_OF[c]:
                places = _places(options, unit, d)
                if not places:
                    text = f"no place for {_a(d)} in {unit.name}"
                    found.append(_traced(steps, ruled_out_by, unit.cells, text, _absent(unit, places, d)))
                elif len(places) == 1 and places[0] not in reached:
                    queue.append((places[0], d, _absent(unit, places, d)))
                    reached.add(places[0])
        if found:
            return min(found, key=lambda contradiction: len(contradiction.steps))
    return None


def _traced(
    steps: list[tuple[int, int, Exclusions]],
    ruled_out_by: dict[tuple[int, int], int],
    clash: tuple[int, ...],
    text: str,
    needs: Exclusions,
) -> Contradiction:
    """Keep only the steps that the clash depends on."""
    used: set[int] = set()
    given: set[tuple[int, int]] = set()
    pending = list(needs)
    while pending:
        exclusion = pending.pop()
        if exclusion not in ruled_out_by:
            given.add(exclusion)
        elif (index := ruled_out_by[exclusion]) not in used:
            used.add(index)
            pending += steps[index][2]
    return Contradiction(tuple(steps[i][:2] for i in sorted(used)), clash, text, frozenset(given))


def _fullest_unit(cell: int, values: list[int]) -> Unit:
    return min(UNITS_OF[cell], key=lambda unit: sum(1 for c in unit.cells if not values[c]))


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


def _relevant(chain: list[Elimination], needs: Exclusions, base: Candidates) -> list[Elimination]:
    """Drop the eliminations that nothing depends on, so that the hint stays short."""

    def open_needs(needs: Exclusions) -> set[tuple[int, int]]:
        return {(cell, digit) for cell, digit in needs if digit in base[cell]}

    missing = open_needs(needs)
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
