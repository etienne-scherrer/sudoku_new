import React from 'react';
import { render, screen, fireEvent, waitFor, within, cleanup } from '@testing-library/react';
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
const moreButton = () => screen.getByRole('button', { name: 'Menu' });
const inDialog = name => within(screen.getByRole('dialog')).getByRole('button', { name });

function chooseFromMenu(name) {
  fireEvent.click(moreButton());
  fireEvent.click(screen.getByRole('button', { name }));
}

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

test('number pad fills, replaces and erases the selected cell', () => {
  fireEvent.focus(cell(5, 5));
  fireEvent.click(screen.getByRole('button', { name: '7' }));
  expect(cell(5, 5).value).toBe('7');
  fireEvent.click(screen.getByRole('button', { name: '8' }));
  expect(cell(5, 5).value).toBe('8');
  fireEvent.click(screen.getByRole('button', { name: 'Erase' }));
  expect(cell(5, 5).value).toBe('');
});

test('number pad ignores presses without a selection or on a given', () => {
  fireEvent.click(screen.getByRole('button', { name: '7' }));
  fireEvent.focus(cell(1, 1));
  fireEvent.click(screen.getByRole('button', { name: '7' }));
  expect(cell(1, 1).value).toBe('1');
});

test('conflicts are still detected after solve and clear', async () => {
  fireEvent.click(screen.getByText('Solve'));
  await screen.findByText('Puzzle complete!');
  fireEvent.click(screen.getByText('Close'));
  chooseFromMenu('Clear');
  fireEvent.click(inDialog('Clear'));

  fireEvent.change(cell(1, 9), { target: { value: '1' } });
  expect(cell(1, 1).className).toContain('conflict');
  expect(cell(1, 9).className).toContain('conflict');
});

test.each(['Clear', 'Generate'])('%s keeps the digits until it is confirmed', async name => {
  const puzzleRequests = () => fetch.mock.calls.filter(([url]) => url.endsWith('/puzzle')).length;
  fireEvent.change(cell(5, 5), { target: { value: '7' } });
  const before = puzzleRequests();

  chooseFromMenu(name);
  fireEvent.click(inDialog('Cancel'));
  chooseFromMenu(name);
  fireEvent.keyDown(inDialog('Cancel'), { key: 'Escape' });
  expect(screen.queryByRole('dialog')).toBeNull();
  expect(cell(5, 5).value).toBe('7');
  expect(puzzleRequests()).toBe(before);

  chooseFromMenu(name);
  fireEvent.click(inDialog(name));
  await waitFor(() => expect(cell(5, 5).value).toBe(''));
  expect(screen.queryByRole('dialog')).toBeNull();
});

test('the menu closes after a choice, on Escape and on a press elsewhere', () => {
  const isOpen = () => screen.queryByText('Generate') !== null;
  expect(isOpen()).toBe(false);

  fireEvent.click(moreButton());
  expect(isOpen()).toBe(true);
  fireEvent.click(screen.getByText('Clear'));
  expect(isOpen()).toBe(false);
  fireEvent.click(inDialog('Cancel'));

  fireEvent.click(moreButton());
  fireEvent.keyDown(screen.getByText('Clear'), { key: 'Escape' });
  expect(isOpen()).toBe(false);
  expect(document.activeElement).toBe(moreButton());

  fireEvent.click(moreButton());
  fireEvent.pointerDown(cell(5, 5));
  expect(isOpen()).toBe(false);
});
