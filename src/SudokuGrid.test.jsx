import React from 'react';
import { render, screen, fireEvent, waitFor, cleanup } from '@testing-library/react';
import SudokuGrid from './SudokuGrid';

// Row 1 is 1, 2 and seven blanks; the other rows are blank.
const puzzle = () =>
  Array.from({ length: 9 }, (_, r) =>
    Array.from({ length: 9 }, (_, c) => {
      const value = r === 0 && c < 2 ? c + 1 : 0;
      return { value, readOnly: value !== 0 };
    })
  );

const solution = () =>
  puzzle().map((row, r) =>
    row.map((cell, c) => ({ ...cell, value: ((r * 3 + Math.floor(r / 3) + c) % 9) + 1 }))
  );

const cell = (row, col) => screen.getByLabelText(`Row ${row} Column ${col}`);

beforeEach(async () => {
  localStorage.clear();
  vi.stubGlobal('fetch', vi.fn(async url => ({
    ok: true,
    json: async () => (url.endsWith('/solve') ? { result: solution() } : puzzle()),
  })));
  render(<SudokuGrid />);
  await waitFor(() => expect(cell(1, 1).value).toBe('1'));
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

test('conflicts are still detected after solve and clear', async () => {
  fireEvent.click(screen.getByText('Solve'));
  await screen.findByText('Puzzle complete!');
  fireEvent.click(screen.getByText('Close'));
  fireEvent.click(screen.getByText('Clear'));

  fireEvent.change(cell(1, 9), { target: { value: '1' } });
  expect(cell(1, 1).className).toContain('conflict');
  expect(cell(1, 9).className).toContain('conflict');
});
