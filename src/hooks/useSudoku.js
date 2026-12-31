import { useState, useEffect } from 'react';
import { shrinkPhoto } from '../shrinkPhoto';

export function computeConflicts(grid) {
  const conflicts = new Set();
  for (let row = 0; row < 9; row++) {
    for (let col = 0; col < 9; col++) {
      const val = grid[row][col].value;
      if (!val) continue;
      for (let c = 0; c < 9; c++) {
        if (c !== col && grid[row][c].value === val) {
          conflicts.add(`${row}-${col}`);
          conflicts.add(`${row}-${c}`);
        }
      }
      for (let r = 0; r < 9; r++) {
        if (r !== row && grid[r][col].value === val) {
          conflicts.add(`${row}-${col}`);
          conflicts.add(`${r}-${col}`);
        }
      }
      const startRow = Math.floor(row / 3) * 3;
      const startCol = Math.floor(col / 3) * 3;
      for (let r = startRow; r < startRow + 3; r++) {
        for (let c = startCol; c < startCol + 3; c++) {
          if ((r !== row || c !== col) && grid[r][c].value === val) {
            conflicts.add(`${row}-${col}`);
            conflicts.add(`${r}-${c}`);
          }
        }
      }
    }
  }
  return conflicts;
}

const initialGrid = () =>
  Array.from({ length: 9 }, () =>
    Array.from({ length: 9 }, () => ({ value: '', readOnly: false, uncertain: false, notes: [] }))
  );

const shareUnit = (row, col, otherRow, otherCol) =>
  row === otherRow ||
  col === otherCol ||
  (Math.floor(row / 3) === Math.floor(otherRow / 3) && Math.floor(col / 3) === Math.floor(otherCol / 3));

const isEmpty = grid => grid.every(row => row.every(cell => cell.value === ''));

// The API sends numbers (0 = empty) while typed input is a string. Cells always
// hold strings so that conflict and same-value comparisons work.
export function normalizeGrid(data) {
  return data.map(row =>
    row.map(cell => ({
      value: cell.value ? String(cell.value) : '',
      readOnly: Boolean(cell.readOnly),
      uncertain: Boolean(cell.uncertain),
      notes: cell.notes ?? [],
    }))
  );
}

export default function useSudoku() {
  const [grid, setGrid] = useState(initialGrid());
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [victoryDismissed, setVictoryDismissed] = useState(false);
  const [importing, setImporting] = useState(false);
  const [importError, setImportError] = useState('');
  const [reviewing, setReviewing] = useState(
    () => localStorage.getItem('sudokuReviewing') === 'true'
  );

  // Kept after the review, because a hint can send the player back to it
  const [photo, setPhoto] = useState(() => localStorage.getItem('sudokuPhoto'));

  // The player types in the printed digits of a puzzle
  const [entering, setEntering] = useState(
    () => localStorage.getItem('sudokuEntering') === 'true'
  );

  // What undo goes back to, the latest last. A review starts and ends with none.
  const [past, setPast] = useState([]);

  const remember = () => setPast([...past, { grid, photo, entering }]);

  const undo = () => {
    const last = past.at(-1);
    if (!last) return;
    setGrid(last.grid);
    setPhoto(last.photo);
    setEntering(last.entering);
    setPast(past.slice(0, -1));
    setVictoryDismissed(false);
  };

  const [hintState, setHintState] = useState(null);
  // A hint is only true for the grid it was asked for, so any edit closes it.
  const hint = hintState?.grid === grid ? hintState : null;

  const conflicts = computeConflicts(grid);
  const allFilled = grid.every(row => row.every(cell => cell.value !== ''));
  const isComplete = allFilled && conflicts.size === 0 && !victoryDismissed && !reviewing && !entering;
  const isModalOpen = loading || !!error || isComplete;

  useEffect(() => {
    const saved = localStorage.getItem('sudokuGrid');
    const parsed = JSON.parse(saved);
    if (parsed && parsed.length) {
      setGrid(normalizeGrid(parsed));
    } else {
      fetchGrid('easy');
    }
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    localStorage.setItem('sudokuGrid', JSON.stringify(grid));
  }, [grid]);

  useEffect(() => {
    localStorage.setItem('sudokuReviewing', String(reviewing));
  }, [reviewing]);

  useEffect(() => {
    localStorage.setItem('sudokuEntering', String(entering));
  }, [entering]);

  useEffect(() => {
    if (photo) localStorage.setItem('sudokuPhoto', photo);
    else localStorage.removeItem('sudokuPhoto');
  }, [photo]);

  async function fetchGrid(level) {
    setLoading(true);
    setVictoryDismissed(false);
    try {
      const response = await fetch(`/api/puzzle?level=${level}`);
      if (!response.ok) throw new Error(`HTTP error! status: ${response.status}`);
      const data = await response.json();
      // There is nothing to go back to before the very first puzzle
      if (!isEmpty(grid)) remember();
      setGrid(normalizeGrid(data));
      setPhoto(null);
      setEntering(false);
      setError('');
    } catch {
      setError('Failed to load the grid. Please try again.');
    } finally {
      setLoading(false);
    }
  }

  async function solveSudoku() {
    setLoading(true);
    setVictoryDismissed(false);
    try {
      const response = await fetch('/api/puzzle/solve', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ grid }),
      });
      if (!response.ok) throw new Error(`HTTP error! status: ${response.status}`);
      const data = await response.json();
      if (data.error) {
        setError(data.error);
      } else {
        remember();
        setGrid(normalizeGrid(data.result));
        setError('');
      }
    } catch {
      setError('Failed to solve the grid. Please try again.');
    } finally {
      setLoading(false);
    }
  }

  async function fetchHint() {
    setLoading(true);
    try {
      const response = await fetch('/api/puzzle/hint', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ grid }),
      });
      if (!response.ok) throw new Error(`HTTP error! status: ${response.status}`);
      setHintState({ grid, answer: await response.json(), stage: 0 });
      setError('');
    } catch {
      setError('Failed to get a hint. Please try again.');
    } finally {
      setLoading(false);
    }
  }

  const showMoreOfHint = () => setHintState(h => ({ ...h, stage: h.stage + 1 }));

  const closeHint = () => setHintState(null);

  const fillHint = () => {
    const { cell: [row, col], value } = hint.answer;
    handleInputChange(String(value), row, col);
  };

  const clearImportError = () => setImportError('');

  // Without corners the server looks for the grid itself
  async function importGrid(file, corners) {
    setImporting(true);
    setImportError('');
    try {
      const formData = new FormData();
      formData.append('image', await shrinkPhoto(file), file.name);
      if (corners) formData.append('corners', JSON.stringify(corners));
      const response = await fetch('/api/puzzle/import', {
        method: 'POST',
        body: formData,
      });
      if (!response.ok) throw new Error(`HTTP error! status: ${response.status}`);
      const data = await response.json();
      if (data.error) {
        setImportError(data.error);
        return { needsCorners: data.needsCorners };
      }
      setGrid(normalizeGrid(data.grid));
      setPhoto(data.photo);
      setPast([]);
      setEntering(false);
      setReviewing(true);
      setVictoryDismissed(false);
      setImportError('');
      return { corners: data.corners };
    } catch {
      setImportError('Failed to import image. Please try again.');
      return {};
    } finally {
      setImporting(false);
    }
  }

  const clearGrid = () => {
    remember();
    setGrid(g =>
      g.map(row =>
        row.map(cell => ({ ...cell, value: cell.readOnly ? cell.value : '', notes: [] }))
      )
    );
    setVictoryDismissed(false);
  };

  const startEntering = () => {
    remember();
    setGrid(initialGrid());
    setPhoto(null);
    setEntering(true);
    setVictoryDismissed(false);
  };

  const isLocked = (rowIndex, colIndex) =>
    grid[rowIndex][colIndex].readOnly && !reviewing && !entering;

  const updateCell = (rowIndex, colIndex, change) => {
    remember();
    setGrid(g =>
      g.map((row, r) =>
        row.map((cell, c) =>
          r === rowIndex && c === colIndex ? { ...cell, ...change(cell) } : cell
        )
      )
    );
  };

  const handleInputChange = (value, rowIndex, colIndex) => {
    if (isLocked(rowIndex, colIndex) || !/^[1-9]?$/.test(value)) return;
    const cell = grid[rowIndex][colIndex];
    if (cell.value === value && !cell.uncertain && !cell.notes.length) return;
    updateCell(rowIndex, colIndex, () => ({
      value,
      uncertain: false,
      notes: [],
      // A digit that the player had filled in before stays theirs when they correct it
      ...(entering && { readOnly: value !== '' && (cell.readOnly || cell.value === '') }),
    }));
    setGrid(g =>
      g.map((row, r) =>
        row.map((other, c) =>
          other.notes.includes(value) && shareUnit(rowIndex, colIndex, r, c)
            ? { ...other, notes: other.notes.filter(note => note !== value) }
            : other
        )
      )
    );
  };

  const toggleNote = (digit, rowIndex, colIndex) => {
    const { value, readOnly, notes } = grid[rowIndex][colIndex];
    if (value || readOnly || !/^[1-9]$/.test(digit)) return;
    updateCell(rowIndex, colIndex, () => ({
      notes: notes.includes(digit) ? notes.filter(note => note !== digit) : [...notes, digit],
    }));
  };

  const togglePrinted = (rowIndex, colIndex) => {
    updateCell(rowIndex, colIndex, cell => ({ readOnly: !cell.readOnly, uncertain: false }));
  };

  // Back to where the printed digits came from
  const correctPrinted = () => {
    closeHint();
    setPast([]);
    if (photo) setReviewing(true);
    else setEntering(true);
  };

  const lockPrinted = () => {
    setPast([]);
    setGrid(g =>
      g.map(row =>
        row.map(cell => ({
          ...cell,
          readOnly: cell.readOnly && cell.value !== '',
          uncertain: false,
        }))
      )
    );
    setReviewing(false);
    setEntering(false);
  };

  const handleKeyDown = (e, rowIndex, colIndex) => {
    let newRowIndex = rowIndex;
    let newColIndex = colIndex;
    const startRowIndex = rowIndex;
    const startColIndex = colIndex;

    switch (e.key) {
      case 'Escape':
        e.target.blur();
        return;
      case 'ArrowRight':
      case 'Tab':
        e.preventDefault();
        do {
          newColIndex++;
          if (newColIndex > 8) { newColIndex = 0; newRowIndex++; }
          if (newRowIndex > 8) newRowIndex = 0;
        } while (
          isLocked(newRowIndex, newColIndex) &&
          !(newRowIndex === startRowIndex && newColIndex === startColIndex)
        );
        break;
      case 'ArrowLeft':
        e.preventDefault();
        do {
          newColIndex--;
          if (newColIndex < 0) { newColIndex = 8; newRowIndex--; }
          if (newRowIndex < 0) newRowIndex = 8;
        } while (
          isLocked(newRowIndex, newColIndex) &&
          !(newRowIndex === startRowIndex && newColIndex === startColIndex)
        );
        break;
      case 'ArrowUp':
        e.preventDefault();
        do {
          newRowIndex--;
          if (newRowIndex < 0) { newRowIndex = 8; newColIndex--; }
          if (newColIndex < 0) newColIndex = 8;
        } while (
          isLocked(newRowIndex, newColIndex) &&
          !(newRowIndex === startRowIndex && newColIndex === startColIndex)
        );
        break;
      case 'ArrowDown':
        e.preventDefault();
        do {
          newRowIndex++;
          if (newRowIndex > 8) { newRowIndex = 0; newColIndex++; }
          if (newColIndex > 8) newColIndex = 0;
        } while (
          isLocked(newRowIndex, newColIndex) &&
          !(newRowIndex === startRowIndex && newColIndex === startColIndex)
        );
        break;
      default:
        return;
    }

    if (newRowIndex !== rowIndex || newColIndex !== colIndex) {
      const next = document.querySelector(
        `input[data-row="${newRowIndex}"][data-col="${newColIndex}"]`
      );
      if (next) next.focus();
    }
  };

  const dismissModal = () => {
    if (error) setError('');
    else if (isComplete) setVictoryDismissed(true);
  };

  return {
    grid,
    conflicts,
    isComplete,
    isModalOpen,
    loading,
    error,
    importing,
    importError,
    fetchGrid,
    solveSudoku,
    importGrid,
    clearImportError,
    clearGrid,
    undo,
    canUndo: past.length > 0,
    reviewing,
    photo,
    isLocked,
    togglePrinted,
    entering,
    startEntering,
    toggleNote,
    correctPrinted,
    lockPrinted,
    hint,
    fetchHint,
    showMoreOfHint,
    fillHint,
    closeHint,
    handleInputChange,
    handleKeyDown,
    dismissModal,
  };
}
