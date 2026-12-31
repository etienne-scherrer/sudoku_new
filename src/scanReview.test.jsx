import React from 'react';
import { render, screen, fireEvent, waitFor, cleanup } from '@testing-library/react';
import SudokuGrid from './SudokuGrid';

const empty = () =>
  Array.from({ length: 9 }, () =>
    Array.from({ length: 9 }, () => ({ value: 0, readOnly: false, uncertain: false }))
  );

const solved = () =>
  empty().map((row, r) =>
    row.map((cell, c) => ({ ...cell, value: ((r * 3 + Math.floor(r / 3) + c) % 9) + 1 }))
  );

// A printed 5, a handwritten 7 the scanner doubts, and nothing else.
const scanned = () => {
  const grid = empty();
  grid[0][0] = { value: 5, readOnly: true, uncertain: false };
  grid[0][1] = { value: 7, readOnly: false, uncertain: true };
  return grid;
};

const cell = (row, col) => screen.getByLabelText(new RegExp(`^Row ${row} Column ${col}\\b`));
const button = name => screen.getByRole('button', { name });
const PHOTO = 'data:image/jpeg;base64,cGhvdG8=';
const photo = () => screen.queryByRole('img', { name: 'Your photo' });
const isUncertain =element => /uncertain/.test(element.getAttribute('aria-label'));

let scanResult;

beforeEach(() => {
  localStorage.clear();
  URL.createObjectURL = () => 'blob:photo';
  URL.revokeObjectURL = () => {};
  scanResult = scanned();
  vi.stubGlobal('fetch', vi.fn(async url => ({
    ok: true,
    json: async () => (url.endsWith('/import') ? { grid: scanResult, photo: PHOTO } : empty()),
  })));
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

async function scan() {
  const { container } = render(<SudokuGrid />);
  await waitFor(() => expect(screen.queryByText('Loading...')).toBeNull());
  const photo = new File(['photo'], 'photo.png', { type: 'image/png' });
  fireEvent.change(container.querySelector('input[type=file]'), { target: { files: [photo] } });
  const dialog = await screen.findByText('Import from image');
  fireEvent.click([...dialog.parentElement.querySelectorAll('button')].at(-1));
  await screen.findByRole('button', { name: 'Done' });
}

test('a scanned digit can be corrected, which settles its doubt', async () => {
  await scan();
  expect(isUncertain(cell(1, 2))).toBe(true);

  fireEvent.focus(cell(1, 2));
  fireEvent.click(button('1'));

  expect(cell(1, 2).value).toBe('1');
  expect(isUncertain(cell(1, 2))).toBe(false);
});

test('printed digits can be corrected during the review and are locked after it', async () => {
  await scan();
  fireEvent.focus(cell(1, 1));
  fireEvent.click(button('6'));
  expect(cell(1, 1).value).toBe('6');

  fireEvent.click(button('Done'));
  fireEvent.focus(cell(1, 1));
  fireEvent.click(button('8'));
  expect(cell(1, 1).value).toBe('6');
});

test('a digit taken for handwriting can be switched to printed', async () => {
  await scan();
  fireEvent.focus(cell(1, 2));
  fireEvent.click(button('Mark as printed'));
  fireEvent.click(button('Done'));

  fireEvent.focus(cell(1, 2));
  fireEvent.click(button('3'));
  expect(cell(1, 2).value).toBe('7');
});

test('a full grid is not celebrated before the review is done', async () => {
  scanResult = solved();
  await scan();
  expect(screen.queryByText('Puzzle complete!')).toBeNull();

  fireEvent.click(button('Done'));
  expect(screen.getByText('Puzzle complete!')).toBeTruthy();
});

test('the review survives a reload', async () => {
  await scan();
  cleanup();
  render(<SudokuGrid />);

  expect(button('Done')).toBeTruthy();
  expect(isUncertain(cell(1, 2))).toBe(true);
  expect(photo().src).toBe(PHOTO);
});

test('the photo is shown during the review only', async () => {
  await scan();
  expect(photo().src).toBe(PHOTO);

  fireEvent.click(button('Done'));
  expect(photo()).toBeNull();
});

test('the photo of an earlier scan is not shown for a new puzzle', async () => {
  await scan();
  fireEvent.click(button('Done'));
  fireEvent.click(button('Generate'));
  await waitFor(() => expect(screen.queryByText('Loading...')).toBeNull());

  expect(localStorage.getItem('sudokuPhoto')).toBeNull();
});

test('the review says how many cells to check until they are settled', async () => {
  await scan();
  expect(screen.getByText(/1 cell marked in yellow/)).toBeTruthy();

  fireEvent.focus(cell(1, 2));
  fireEvent.click(button('1'));
  expect(screen.queryByText(/marked in yellow/)).toBeNull();
});
