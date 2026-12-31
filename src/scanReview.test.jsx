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

const CORNERS = [[0.1, 0.2], [0.8, 0.2], [0.8, 0.9], [0.1, 0.9]];

let scanResult;
let scanAnswer; // replaces the whole answer of the server

beforeEach(() => {
  localStorage.clear();
  URL.createObjectURL = () => 'blob:photo';
  URL.revokeObjectURL = () => {};
  scanResult = scanned();
  scanAnswer = undefined;
  vi.stubGlobal('fetch', vi.fn(async url => ({
    ok: true,
    json: async () => {
      if (!url.endsWith('/import')) return empty();
      return scanAnswer ?? { grid: scanResult, photo: PHOTO, corners: CORNERS };
    },
  })));
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

async function choosePhoto() {
  const { container } = render(<SudokuGrid />);
  await waitFor(() => expect(screen.queryByText('Loading...')).toBeNull());
  const photo = new File(['photo'], 'photo.png', { type: 'image/png' });
  fireEvent.change(container.querySelector('input[type=file]'), { target: { files: [photo] } });
  await screen.findByText('Import from image');
}

function confirmImport() {
  const dialog = screen.getByText('Import from image').parentElement;
  fireEvent.click([...dialog.querySelectorAll('button')].at(-1));
}

async function scan() {
  await choosePhoto();
  confirmImport();
  await screen.findByRole('button', { name: 'Done' });
}

function sentCorners() {
  const [, request] = fetch.mock.calls.filter(([url]) => url.endsWith('/import')).at(-1);
  return JSON.parse(request.body.get('corners'));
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
  fireEvent.click(button('Menu'));
  fireEvent.click(button('Generate')); // in the menu, which then closes
  fireEvent.click(button('Generate')); // in the confirmation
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

test('a photo without a grid can be read after placing the corners', async () => {
  scanAnswer = { error: 'No sudoku grid found in this image.', needsCorners: true };
  await choosePhoto();
  expect(screen.queryByRole('button', { name: 'Top left corner' })).toBeNull();
  confirmImport();

  const corner = await screen.findByRole('button', { name: 'Top left corner' });
  const before = parseFloat(corner.style.left);
  fireEvent.keyDown(corner, { key: 'ArrowRight' });
  expect(parseFloat(corner.style.left)).toBeGreaterThan(before);

  scanAnswer = undefined;
  fireEvent.click(button('Try again'));
  await screen.findByRole('button', { name: 'Done' });
  expect(sentCorners()).toHaveLength(4);
  expect(sentCorners()[0][0] * 100).toBeCloseTo(parseFloat(corner.style.left));
});

test('the review offers to move the corners that the scan used', async () => {
  await scan();
  expect(sentCorners()).toBeNull();

  fireEvent.click(button('Adjust corners'));
  fireEvent.keyDown(button('Bottom right corner'), { key: 'ArrowDown' });
  fireEvent.click(button('Import'));

  await waitFor(() => expect(sentCorners()).not.toBeNull());
  expect(sentCorners().slice(0, 2)).toEqual(CORNERS.slice(0, 2));
  expect(sentCorners()[2][1]).toBeGreaterThan(CORNERS[2][1]);
});

test('the corners cannot be moved after a reload, which loses the photo', async () => {
  await scan();
  cleanup();
  render(<SudokuGrid />);

  expect(screen.queryByRole('button', { name: 'Adjust corners' })).toBeNull();
});

const PUZZLE = [
  '530070000', '600195000', '098000060', '800060003', '400803001', '700020006', '060000280', '000419005', '000080079',
];
const printed = () => PUZZLE.map(row => [...row].map(digit => (
  { value: Number(digit), readOnly: digit !== '0', uncertain: false }
)));
const warning = () => screen.queryByText(/exactly one solution/);

test('the review does not warn about a puzzle that works out', async () => {
  scanResult = printed();
  await scan();

  expect(warning()).toBeNull();
});

test('the review warns about a misread puzzle until it is corrected', async () => {
  scanResult = printed();
  scanResult[0][0].value = 8; // a 5 that was misread, and there is an 8 below it
  await scan();
  expect(warning()).toBeTruthy();

  fireEvent.focus(cell(1, 1));
  fireEvent.click(button('5'));
  expect(warning()).toBeNull();
});

test('the review warns when printed digits were taken for handwriting', async () => {
  scanResult = printed().map(row => row.map(digit => ({ ...digit, readOnly: false })));
  await scan();

  expect(warning()).toBeTruthy();
});
