const INDEXES = [0, 1, 2, 3, 4, 5, 6, 7, 8];
const UNITS = INDEXES.flatMap(unit => [
  INDEXES.map(i => unit * 9 + i),
  INDEXES.map(i => i * 9 + unit),
  INDEXES.map(i => (Math.floor(unit / 3) * 3 + Math.floor(i / 3)) * 9 + (unit % 3) * 3 + (i % 3)),
]);
const PEERS = Array.from({ length: 81 }, (_, cell) => new Set(
  UNITS.filter(unit => unit.includes(cell)).flat().filter(peer => peer !== cell)
));

// Takes the 81 values of a grid, with 0 for an empty cell
export function hasOneSolution(values) {
  // It is proven that fewer than 17 digits never suffice, and a nearly empty grid is slow to search
  if (values.filter(Boolean).length < 17) return false;
  const options = new Map();
  for (let cell = 0; cell < 81; cell++) {
    const taken = new Set([...PEERS[cell]].map(peer => values[peer]));
    if (!values[cell]) options.set(cell, INDEXES.map(i => i + 1).filter(digit => !taken.has(digit)));
    else if (taken.has(values[cell])) return false;
  }
  return countSolutions(options, 2) === 1;
}

function countSolutions(options, limit) {
  if (options.size === 0) return 1;
  let count = 0;
  for (const [cell, digit] of fewestMoves(options)) {
    const remaining = new Map();
    for (const [other, digits] of options) {
      if (other !== cell) remaining.set(other, PEERS[cell].has(other) ? digits.filter(d => d !== digit) : digits);
    }
    count += countSolutions(remaining, limit - count);
    if (count >= limit) break;
  }
  return count;
}

// The digits of one cell, or the places of one digit. Looking at the places too keeps hard puzzles fast.
function fewestMoves(options) {
  let best = null;
  const consider = moves => { if (!best || moves.length < best.length) best = moves; };

  for (const [cell, digits] of options) consider(digits.map(digit => [cell, digit]));
  if (best.length <= 1) return best;

  for (const unit of UNITS) {
    const open = unit.filter(cell => options.has(cell));
    const digits = new Set(open.flatMap(cell => options.get(cell)));
    if (digits.size < open.length) return [];
    for (const digit of digits) {
      consider(open.filter(cell => options.get(cell).includes(digit)).map(cell => [cell, digit]));
    }
  }
  return best;
}
