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
const button = name => screen.getByRole('button', { name });
const inDialog = name => within(screen.getByRole('dialog')).getByRole('button', { name });
const enter = (row, col, value) => fireEvent.change(cell(row, col), { target: { value } });

function choose(menu, item) {
  fireEvent.click(button(menu));
  fireEvent.click(button(item));
}

async function solve() {
  choose('Menu', 'Solve');
  await screen.findByText('Puzzle complete!');
  fireEvent.click(button('Close'));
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
  fireEvent.click(button('7'));
  expect(cell(5, 5).value).toBe('7');
  fireEvent.click(button('8'));
  expect(cell(5, 5).value).toBe('8');
  fireEvent.click(button('Erase'));
  expect(cell(5, 5).value).toBe('');
});

test('number pad ignores presses without a selection or on a given', () => {
  fireEvent.click(button('7'));
  fireEvent.focus(cell(1, 1));
  fireEvent.click(button('7'));
  fireEvent.click(button('Erase'));
  expect(cell(1, 1).value).toBe('1');
});

test('number pad counts how many of each digit are left', () => {
  expect(button('1').textContent).toBe('18');
  enter(5, 5, '1');
  expect(button('1').textContent).toBe('17');
});

test('undo takes back one step at a time', async () => {
  expect(button('Undo').disabled).toBe(true);
  enter(5, 5, '7');
  enter(5, 5, '8');
  enter(6, 6, '9');

  fireEvent.click(button('Undo'));
  expect(cell(6, 6).value).toBe('');
  fireEvent.click(button('Undo'));
  expect(cell(5, 5).value).toBe('7');
  fireEvent.click(button('Undo'));
  expect(cell(5, 5).value).toBe('');
  expect(button('Undo').disabled).toBe(true);
});

test('undo brings back what clearing, solving and generating replaced', async () => {
  enter(5, 5, '7');

  choose('Menu', 'Clear');
  fireEvent.click(inDialog('Clear'));
  fireEvent.click(button('Undo'));
  expect(cell(5, 5).value).toBe('7');

  await solve();
  fireEvent.click(button('Undo'));
  expect(cell(5, 5).value).toBe('7');
  expect(cell(9, 9).value).toBe('');

  choose('New puzzle', 'Generate a puzzle');
  fireEvent.click(inDialog('Easy'));
  await waitFor(() => expect(cell(5, 5).value).toBe(''));
  fireEvent.click(button('Undo'));
  expect(cell(5, 5).value).toBe('7');
});

const notes = (row, col) => cell(row, col).parentElement.textContent;

test('notes are switched on and off per digit and give way to a digit', () => {
  fireEvent.focus(cell(5, 5));
  fireEvent.click(button('Notes'));
  fireEvent.click(button('7'));
  fireEvent.click(button('3'));
  enter(5, 5, '4');
  expect(notes(5, 5)).toBe('347');
  expect(cell(5, 5).value).toBe('');
  fireEvent.click(button('4'));
  expect(notes(5, 5)).toBe('37');

  fireEvent.click(button('Notes'));
  fireEvent.click(button('7'));
  expect(cell(5, 5).value).toBe('7');
  expect(notes(5, 5)).toBe('');

  fireEvent.click(button('Undo'));
  expect(notes(5, 5)).toBe('37');
  fireEvent.click(button('Erase'));
  expect(notes(5, 5)).toBe('');
});

test('a digit removes itself from the notes in its row, column and box', () => {
  const [row, column, box, elsewhere] = [[5, 9], [9, 5], [4, 4], [8, 8]];
  fireEvent.click(button('Notes'));
  for (const [r, c] of [row, column, box, elsewhere]) {
    enter(r, c, '7');
    enter(r, c, '3');
  }
  fireEvent.click(button('Notes'));

  enter(5, 5, '7');
  expect([row, column, box, elsewhere].map(([r, c]) => notes(r, c))).toEqual(['3', '3', '3', '37']);

  fireEvent.click(button('Undo'));
  expect([row, column, box].map(([r, c]) => notes(r, c))).toEqual(['37', '37', '37']);
});

test('notes leave digits alone, survive a reload and go with a clear', () => {
  enter(5, 5, '7');
  fireEvent.click(button('Notes'));
  enter(5, 5, '4');
  enter(1, 1, '4');
  expect(cell(5, 5).value).toBe('7');
  expect(notes(5, 5) + notes(1, 1)).toBe('');

  enter(6, 6, '2');
  cleanup();
  render(<SudokuGrid />);
  expect(notes(6, 6)).toBe('2');

  choose('Menu', 'Clear');
  fireEvent.click(inDialog('Clear'));
  expect(notes(6, 6)).toBe('');
});

test.each(['Backspace', 'Delete'])('%s clears a cell, but not a given', key => {
  enter(5, 5, '7');
  fireEvent.click(button('Notes'));
  enter(6, 6, '2');
  for (const [row, col] of [[5, 5], [6, 6], [1, 1]]) fireEvent.keyDown(cell(row, col), { key });
  expect(cell(5, 5).value).toBe('');
  expect(notes(6, 6)).toBe('');
  expect(cell(1, 1).value).toBe('1');
});

test('a puzzle entered by hand is locked once it is done', () => {
  choose('New puzzle', 'Enter by hand');
  fireEvent.click(inDialog('Empty the board'));
  expect(cell(1, 1).value).toBe('');
  expect(button('Done').disabled).toBe(true);

  enter(1, 1, '6');
  enter(1, 1, '5');
  enter(2, 5, '3');
  enter(2, 5, '');
  fireEvent.click(button('Done'));

  enter(1, 1, '9');
  enter(2, 5, '4');
  expect(cell(1, 1).value).toBe('5');
  expect(cell(2, 5).value).toBe('4');
  expect(button('Hint')).toBeTruthy();
});

test('undo leads from entering by hand back to the puzzle before', () => {
  enter(5, 5, '7');
  choose('New puzzle', 'Enter by hand');
  fireEvent.click(inDialog('Empty the board'));
  enter(1, 1, '6');

  fireEvent.click(button('Undo'));
  expect(cell(1, 1).value).toBe('');
  fireEvent.click(button('Undo'));
  expect(cell(1, 1).value).toBe('1');
  expect(cell(5, 5).value).toBe('7');
  expect(button('Hint')).toBeTruthy();
});

test('entering by hand continues after a reload', () => {
  choose('New puzzle', 'Enter by hand');
  fireEvent.click(inDialog('Empty the board'));
  enter(1, 1, '6');
  cleanup();
  render(<SudokuGrid />);
  enter(1, 1, '5');
  expect(cell(1, 1).value).toBe('5');
  expect(button('Done')).toBeTruthy();
});

test('conflicts are still detected after solve and clear', async () => {
  await solve();
  choose('Menu', 'Clear');
  fireEvent.click(inDialog('Clear'));

  enter(1, 9, '1');
  expect(cell(1, 1).className).toContain('conflict');
  expect(cell(1, 9).className).toContain('conflict');
});

const requestedLevels = () => fetch.mock.calls
  .map(([url]) => new URL(url, 'http://localhost'))
  .filter(url => url.pathname === '/api/puzzle')
  .map(url => url.searchParams.get('level'));

test('the first puzzle is easy, and later ones have the chosen level', async () => {
  expect(requestedLevels()).toEqual(['easy']);

  for (const level of ['Hard', 'Medium', 'Easy']) {
    choose('New puzzle', 'Generate a puzzle');
    fireEvent.click(inDialog(level));
    await waitFor(() => expect(screen.queryByText('Loading...')).toBeNull());
  }

  expect(requestedLevels()).toEqual(['easy', 'hard', 'medium', 'easy']);
});

test.each([
  ['Menu', 'Clear', 'Clear'],
  ['New puzzle', 'Generate a puzzle', 'Medium'],
])('%s: %s keeps the digits until it is confirmed', async (menu, item, action) => {
  const puzzleRequests = () => requestedLevels().length;
  enter(5, 5, '7');
  const before = puzzleRequests();

  choose(menu, item);
  fireEvent.click(inDialog('Cancel'));
  choose(menu, item);
  fireEvent.keyDown(inDialog('Cancel'), { key: 'Escape' });
  expect(screen.queryByRole('dialog')).toBeNull();
  expect(cell(5, 5).value).toBe('7');
  expect(puzzleRequests()).toBe(before);

  choose(menu, item);
  fireEvent.click(inDialog(action));
  await waitFor(() => expect(cell(5, 5).value).toBe(''));
  expect(screen.queryByRole('dialog')).toBeNull();
});

test('a menu closes after a choice, on Escape and on a press elsewhere', () => {
  const isOpen = () => screen.queryByText('Solve') !== null;
  expect(isOpen()).toBe(false);

  fireEvent.click(button('Menu'));
  expect(isOpen()).toBe(true);
  fireEvent.click(button('Clear'));
  expect(isOpen()).toBe(false);
  fireEvent.click(inDialog('Cancel'));

  fireEvent.click(button('Menu'));
  fireEvent.keyDown(button('Clear'), { key: 'Escape' });
  expect(isOpen()).toBe(false);
  expect(document.activeElement).toBe(button('Menu'));

  fireEvent.click(button('Menu'));
  fireEvent.pointerDown(cell(5, 5));
  expect(isOpen()).toBe(false);
});
