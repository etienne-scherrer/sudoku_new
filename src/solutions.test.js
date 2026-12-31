import { hasOneSolution } from './solutions';

const digits = text => [...text].map(Number);
const PUZZLE = '530070000600195000098000060800060003400803001700020006060000280000419005000080079';

test('tells a proper puzzle from one with several solutions or none', () => {
  const several = digits(PUZZLE).map((digit, cell) => (cell < 40 ? digit : 0));
  const none = digits(PUZZLE);
  none[2] = 1; // follows the rules for now, but leaves no way to finish

  expect(hasOneSolution(digits(PUZZLE))).toBe(true);
  expect(hasOneSolution(several)).toBe(false);
  expect(hasOneSolution(none)).toBe(false);
  expect(hasOneSolution(Array(81).fill(0))).toBe(false);
});

test('a digit that appears twice in a row leaves no solution', () => {
  const values = digits(PUZZLE);
  values[8] = 5;
  expect(hasOneSolution(values)).toBe(false);
});

test('answers fast enough to run after every correction', () => {
  const hard = digits('000007005600030000000000080000840500000670900700000800040500100085000000000002650');
  const started = performance.now();

  expect(hasOneSolution(hard)).toBe(true);
  expect(performance.now() - started).toBeLessThan(300);
});
