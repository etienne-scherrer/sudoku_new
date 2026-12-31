const keys = (cells = []) => new Set(cells.map(([row, col]) => `${row}-${col}`));

// Up to this many digits, the order in which they follow is easy to see
const MAX_UNNUMBERED = 5;

const assumedDigits = (assumed = []) => new Map(
  assumed.map(({ cell: [row, col], value }, i) => [
    `${row}-${col}`,
    { value, order: assumed.length > MAX_UNNUMBERED ? i + 1 : undefined },
  ])
);

// What a hint shows at its current stage. `next` labels the button that leads one
// stage further, `fill` and `review` offer the matching action.
export function hintView({ answer, stage }) {
  switch (answer.kind) {
    case 'step':
      if (stage === 0) {
        return {
          lines: [`Look at ${answer.area.name}.`],
          area: keys(answer.area.cells),
          next: 'Explain',
        };
      }
      return {
        lines: [
          ...answer.reasons.map(reason => reason.text),
          ...(stage > 1 ? [`The digit is ${answer.value}.`] : []),
        ],
        area: keys(answer.area.cells),
        cells: keys(answer.reasons.flatMap(reason => reason.cells)),
        target: keys([answer.cell]),
        assumed: assumedDigits(answer.assumed),
        clash: keys(answer.clash),
        next: stage === 1 ? 'Show the digit' : undefined,
        fill: stage > 1,
      };
    case 'mistake':
      if (stage === 0) {
        return {
          lines: ['There is a mistake among the filled in digits, so a hint would lead you astray.'],
          next: 'Show where',
        };
      }
      return {
        lines: [
          answer.cells.length === 1 ? 'The red digit is wrong.' : 'The red digits are wrong.',
          'If you scanned the puzzle, compare with your paper.',
        ],
        wrong: keys(answer.cells),
      };
    case 'misread':
      return {
        lines: [
          'The printed digits do not lead to a single solution. One was probably misread, missed or taken for handwriting.',
        ],
        review: true,
      };
    default:
      return { lines: ['The puzzle is already solved.'] };
  }
}
