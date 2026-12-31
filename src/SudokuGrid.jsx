import React, { useState, useMemo } from 'react';
import useSudoku from './hooks/useSudoku';
import SudokuBoard from './components/SudokuBoard';
import NumberPad from './components/NumberPad';
import Controls from './components/Controls';
import ReviewControls from './components/ReviewControls';
import ScanPhoto from './components/ScanPhoto';
import HintPanel from './components/HintPanel';
import MoreMenu from './components/MoreMenu';
import { hintView } from './hintView';
import { hasOneSolution } from './solutions';
import Modal from './components/Modal';
import ImportModal from './components/ImportModal';
import ConfirmModal from './components/ConfirmModal';

const GENERATE = {
  title: 'Replace this puzzle?',
  text: 'You lose this puzzle and every digit you filled in.',
  action: 'Generate',
};
const CLEAR = {
  title: 'Clear your digits?',
  text: 'You lose every digit you filled in. The printed ones stay.',
  action: 'Clear',
};

const DEFAULT_CORNERS = [[0.15, 0.15], [0.85, 0.15], [0.85, 0.85], [0.15, 0.85]];

function computeHighlights(grid, selectedCell) {
  if (!selectedCell) return { peers: new Set(), sameValue: new Set() };
  const { row, col } = selectedCell;
  const value = grid[row][col].value;
  const peers = new Set();
  const sameValue = new Set();

  for (let c = 0; c < 9; c++) if (c !== col) peers.add(`${row}-${c}`);
  for (let r = 0; r < 9; r++) if (r !== row) peers.add(`${r}-${col}`);
  const br = Math.floor(row / 3) * 3;
  const bc = Math.floor(col / 3) * 3;
  for (let r = br; r < br + 3; r++)
    for (let c = bc; c < bc + 3; c++)
      if (r !== row || c !== col) peers.add(`${r}-${c}`);

  if (value > 0)
    for (let r = 0; r < 9; r++)
      for (let c = 0; c < 9; c++)
        if ((r !== row || c !== col) && grid[r][c].value === value)
          sameValue.add(`${r}-${c}`);

  return { peers, sameValue };
}

function SudokuGrid() {
  const {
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
    reviewing,
    photo,
    isLocked,
    togglePrinted,
    startReview,
    finishReview,
    hint,
    fetchHint,
    showMoreOfHint,
    fillHint,
    closeHint,
    handleInputChange,
    handleKeyDown,
    dismissModal,
  } = useSudoku();

  // Both hold { file, corners }: the import in the dialog, and the one under review
  const [pendingImport, setPendingImport] = useState(null);
  const [lastImport, setLastImport] = useState(null);
  const [selectedCell, setSelectedCell] = useState(null);
  const [confirming, setConfirming] = useState(null);
  const { peers, sameValue } = useMemo(
    () => computeHighlights(grid, selectedCell),
    [grid, selectedCell]
  );

  const handleCellKeyDown = (e, row, col) => {
    if (e.key === 'Escape') { setSelectedCell(null); e.target.blur(); return; }
    handleKeyDown(e, row, col);
  };

  const handlePadInput = (value) =>
    handleInputChange(value, selectedCell.row, selectedCell.col);

  // The selection's own highlights would hide those of the hint
  const handleHint = () => {
    setSelectedCell(null);
    fetchHint();
  };

  const view = hint && hintView(hint);
  const comparing = reviewing && Boolean(photo);
  const printedWorkOut = useMemo(
    () => !reviewing || hasOneSolution(grid.flat().map(cell => (cell.readOnly ? Number(cell.value) : 0))),
    [grid, reviewing]
  );

  const openImport = (next) => {
    clearImportError();
    setPendingImport(next);
  };

  const handleImportConfirm = async () => {
    const { file, corners } = pendingImport;
    const result = await importGrid(file, corners);
    if (result.corners) {
      setLastImport({ file, corners: result.corners });
      setPendingImport(null);
    } else if (result.needsCorners) {
      setPendingImport({ file, corners: corners ?? DEFAULT_CORNERS });
    }
  };

  const modalContent = () => {
    if (loading) return <p>Loading...</p>;
    if (isComplete) return <p>Puzzle complete!</p>;
    if (error) return <p>{error}</p>;
    return null;
  };

  return (
    <div>
      <ImportModal
        file={pendingImport?.file}
        corners={pendingImport?.corners}
        onCornersChange={corners => setPendingImport({ ...pendingImport, corners })}
        onConfirm={handleImportConfirm}
        onCancel={() => setPendingImport(null)}
        loading={importing}
        error={importError}
      />
      <Modal isOpen={isModalOpen} onClose={dismissModal}>
        {modalContent()}
      </Modal>
      {confirming && (
        <ConfirmModal
          title={confirming.title}
          text={confirming.text}
          action={confirming.action}
          onConfirm={() => { setConfirming(null); confirming.run(); }}
          onCancel={() => setConfirming(null)}
        />
      )}
      <header className="game-header">
        <h1>Sudoku Solver</h1>
        {!view && !reviewing && (
          <MoreMenu disabled={loading}>
            <button className="more-item" onClick={() => setConfirming({ ...GENERATE, run: fetchGrid })}>
              Generate
            </button>
            <button className="more-item" onClick={() => setConfirming({ ...CLEAR, run: clearGrid })}>
              Clear
            </button>
          </MoreMenu>
        )}
      </header>
      <div
        className={`game${comparing ? ' comparing' : ''}`}
        onBlur={e => { if (!e.currentTarget.contains(e.relatedTarget)) setSelectedCell(null); }}
      >
        {comparing && <ScanPhoto photo={photo} grid={grid} selectedCell={selectedCell} />}
        <SudokuBoard
          grid={grid}
          conflicts={conflicts}
          peers={peers}
          sameValue={sameValue}
          selectedCell={selectedCell}
          hint={view}
          isComplete={isComplete}
          isLocked={isLocked}
          onInputChange={handleInputChange}
          onKeyDown={handleCellKeyDown}
          onCellFocus={setSelectedCell}
        />
        <div className="game-side">
          <NumberPad
            onInput={handlePadInput}
            disabled={!selectedCell || isLocked(selectedCell.row, selectedCell.col)}
          />
          {view ? (
            <HintPanel
              view={view}
              onNext={showMoreOfHint}
              onFill={fillHint}
              onReview={startReview}
              onClose={closeHint}
            />
          ) : reviewing ? (
            <ReviewControls
              selected={selectedCell && grid[selectedCell.row][selectedCell.col]}
              uncertainCount={grid.flat().filter(cell => cell.uncertain).length}
              worksOut={printedWorkOut}
              onTogglePrinted={() => togglePrinted(selectedCell.row, selectedCell.col)}
              onAdjustCorners={comparing && lastImport ? () => openImport(lastImport) : undefined}
              onDone={finishReview}
            />
          ) : (
            <Controls
              onHint={handleHint}
              onSolve={solveSudoku}
              onImport={file => openImport({ file, corners: null })}
              loading={loading}
            />
          )}
        </div>
      </div>
    </div>
  );
}

export default SudokuGrid;
