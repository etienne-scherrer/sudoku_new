import React from 'react';
import { render, screen, fireEvent, waitFor, cleanup } from '@testing-library/react';
import SudokuGrid from './SudokuGrid';

// A printed 5 and a handwritten 7 in row 1, the rest empty.
const puzzle = () => {
  const grid = Array.from({ length: 9 }, () =>
    Array.from({ length: 9 }, () => ({ value: 0, readOnly: false }))
  );
  grid[0][0] = { value: 5, readOnly: true };
  grid[0][1] = { value: 7, readOnly: false };
  return grid;
};

const step = {
  kind: 'step',
  area: { name: 'row 1', cells: Array.from({ length: 9 }, (_, col) => [0, col]) },
  reasons: [
    { text: 'Two cells can only hold 1 and 2.', cells: [[0, 4], [0, 5]] },
    { text: 'Only one digit is left for the outlined cell.', cells: [] },
  ],
  cell: [0, 2],
  value: 3,
};

const cell = (row, col) => screen.getByLabelText(new RegExp(`^Row ${row} Column ${col}\\b`));
const button = name => screen.getByRole('button', { name });
const panel = () => screen.getByRole('status').textContent;
const marked = name => [...document.querySelectorAll(`.${name}`)].map(e => [+e.dataset.row, +e.dataset.col]);

let answer;

beforeEach(async () => {
  localStorage.clear();
  vi.stubGlobal('fetch', vi.fn(async url => {
    if (url.endsWith('/hint')) return { ok: answer !== null, json: async () => answer };
    return { ok: true, json: async () => puzzle() };
  }));
  render(<SudokuGrid />);
  await waitFor(() => expect(cell(1, 1).value).toBe('5'));
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

async function askForHint(response) {
  answer = response;
  fireEvent.click(button('Hint'));
  await waitFor(() => expect(screen.queryByText('Loading...')).toBeNull());
}

test('a hint gives away the area, then the reason, then the digit', async () => {
  await askForHint(step);
  expect(panel()).toContain('row 1');
  expect(panel()).not.toContain('Only one digit');
  expect(marked('hint-area')).toHaveLength(9);
  expect(marked('hint-target')).toEqual([]);

  fireEvent.click(button('Explain'));
  expect(panel()).toContain('Two cells can only hold 1 and 2.');
  expect(panel()).not.toContain('3');
  expect(marked('hint-cell')).toEqual([[0, 4], [0, 5]]);
  expect(marked('hint-target')).toEqual([[0, 2]]);

  fireEvent.click(button('Show the digit'));
  expect(panel()).toContain('3');
  expect(cell(1, 3).value).toBe('');

  fireEvent.click(button('Fill it in'));
  expect(cell(1, 3).value).toBe('3');
  expect(screen.queryByRole('status')).toBeNull();
});

test('a mistake is announced first and located only on request', async () => {
  await askForHint({ kind: 'mistake', cells: [[0, 1]] });
  expect(marked('conflict')).toEqual([]);

  fireEvent.click(button('Show where'));
  expect(marked('conflict')).toEqual([[0, 1]]);

  fireEvent.change(cell(1, 2), { target: { value: '8' } });
  expect(marked('conflict')).toEqual([]);
  expect(button('Hint')).toBeTruthy();
});

test('only the wrong digit is red, not the correct ones it conflicts with', async () => {
  fireEvent.change(cell(1, 2), { target: { value: '5' } });
  expect(marked('conflict')).toEqual([[0, 0], [0, 1]]);

  await askForHint({ kind: 'mistake', cells: [[0, 1]] });
  fireEvent.click(button('Show where'));
  expect(marked('conflict')).toEqual([[0, 1]]);
});

test.each([
  ['the scan review', 'data:image/jpeg;base64,cGhvdG8=', 'Check the scan'],
  ['entering by hand', null, 'Check the digits'],
])('a wrong printed digit leads back to %s, where it can be corrected', async (_, photo, label) => {
  if (photo) {
    cleanup();
    localStorage.setItem('sudokuPhoto', photo);
    render(<SudokuGrid />);
  }
  await askForHint({ kind: 'misread' });
  fireEvent.click(button(label));

  fireEvent.change(cell(1, 1), { target: { value: '6' } });
  expect(cell(1, 1).value).toBe('6');
  expect(button('Done')).toBeTruthy();
});

const whatIf = {
  ...step,
  reasons: [{ text: 'Suppose the outlined cell were a 4.', cells: [] }],
  assumed: [{ cell: [0, 2], value: 4 }, { cell: [3, 2], value: 6 }],
  clash: [[8, 2]],
};
const assumed = () => [...document.querySelectorAll('.assumed-digit')].map(e => e.textContent);

test('an assumption is shown on the board, but never becomes part of the puzzle', async () => {
  const saved = localStorage.getItem('sudokuGrid');
  await askForHint(whatIf);
  expect(assumed()).toEqual([]);

  fireEvent.click(button('Explain'));
  expect(assumed()).toEqual(['4', '6']);
  expect(marked('hint-clash')).toEqual([[8, 2]]);
  expect(cell(1, 3).value).toBe('');
  expect(localStorage.getItem('sudokuGrid')).toBe(saved);

  fireEvent.click(button('Show the digit'));
  fireEvent.click(button('Fill it in'));
  expect(cell(1, 3).value).toBe('3');
  expect(cell(4, 3).value).toBe('');
  expect(assumed()).toEqual([]);
});

test('only a long assumption is numbered', async () => {
  const order = () => [...document.querySelectorAll('.assumed-order')].map(e => e.textContent);
  await askForHint(whatIf);
  fireEvent.click(button('Explain'));
  expect(order()).toEqual([]);
  fireEvent.click(button('Close'));

  const long = [2, 3, 4, 5, 6, 7].map(row => ({ cell: [row, 2], value: row }));
  await askForHint({ ...whatIf, assumed: long });
  fireEvent.click(button('Explain'));
  expect(order()).toEqual(['1', '2', '3', '4', '5', '6']);
});

test('typing a digit closes a hint that no longer matches the grid', async () => {
  await askForHint(step);
  fireEvent.change(cell(5, 5), { target: { value: '4' } });
  expect(screen.queryByRole('status')).toBeNull();
});

test('a failed request is reported', async () => {
  await askForHint(null);
  expect(screen.getByText('Failed to get a hint. Please try again.')).toBeTruthy();
});
