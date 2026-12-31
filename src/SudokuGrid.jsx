import React, { useState, useMemo } from 'react';
import useSudoku from './hooks/useSudoku';
import SudokuBoard from './components/SudokuBoard';
import Header from './components/Header';
import NumberPad from './components/NumberPad';
import ReviewControls from './components/ReviewControls';
import ScanPhoto from './components/ScanPhoto';
import HintPanel from './components/HintPanel';
import { hintView } from './hintView';
import { hasOneSolution } from './solutions';
import Modal from './components/Modal';
import ImportModal from './components/ImportModal';
import ConfirmModal from './components/ConfirmModal';

const GENERATE = {
  title: 'Replace this puzzle?',
  text: 'The new one takes the place of this puzzle and of every digit you filled in. How hard should it be?',
  choices: [
    { label: 'Easy', value: 'easy' },
    { label: 'Medium', value: 'medium' },
    { label: 'Hard', value: 'hard' },
  ],
};
const ENTER = {
  title: 'Start with an empty board?',
  text: 'This removes the puzzle and every digit you filled in, so that you can type in another one.',
  action: 'Empty the board',
};
const CLEAR = {
  title: 'Clear your digits?',
  text: 'This removes every digit and note you filled in. The printed digits stay.',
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
    undo,
    canUndo,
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
  } = useSudoku();

  // Both hold { file, corners }: the import in the dialog, and the one under review
  const [pendingImport, setPendingImport] = useState(null);
  const [lastImport, setLastImport] = useState(null);
  const [selectedCell, setSelectedCell] = useState(null);
  const [confirming, setConfirming] = useState(null);
  const [notesOn, setNotesOn] = useState(false);
  const playing = !reviewing && !entering;
  const noting = notesOn && playing;
  const { peers, sameValue } = useMemo(
    () => computeHighlights(grid, selectedCell),
    [grid, selectedCell]
  );

  const handleCellKeyDown = (e, row, col) => {
    if (e.key === 'Escape') { setSelectedCell(null); e.target.blur(); return; }
    if (e.key === 'z' && (e.ctrlKey || e.metaKey)) { e.preventDefault(); undo(); return; }
    // Left to the browser, the caret decides which of the two works, and notes stay
    if (e.key === 'Backspace' || e.key === 'Delete') {
      e.preventDefault();
      handleInputChange('', row, col);
      return;
    }
    handleKeyDown(e, row, col);
  };

  const handleInput = (value, row, col) =>
    (noting && value ? toggleNote : handleInputChange)(value, row, col);

  const handlePadInput = value => handleInput(value, selectedCell.row, selectedCell.col);

  // The selection's own highlights would hide those of the hint
  const handleHint = () => {
    setSelectedCell(null);
    fetchHint();
  };

  const view = hint && hintView(hint);
  const comparing = reviewing && Boolean(photo);
  const printedWorkOut = useMemo(
    () => playing || hasOneSolution(grid.flat().map(cell => (cell.readOnly ? Number(cell.value) : 0))),
    [grid, playing]
  );

  // The one button that always leads on from here
  const mainAction = () => {
    if (!playing) {
      return { label: 'Done', run: lockPrinted, disabled: grid.flat().every(cell => !cell.value) };
    }
    if (!view) return { label: 'Hint', run: handleHint, disabled: loading };
    if (view.review) return { label: photo ? 'Check the scan' : 'Check the digits', run: correctPrinted };
    if (view.fill) return { label: 'Fill it in', run: fillHint };
    if (view.next) return { label: view.next, run: showMoreOfHint };
    return { label: 'Close', run: closeHint };
  };
  const hintLeadsOn = view && (view.review || view.fill || view.next);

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
    <div className={`page${comparing ? ' comparing' : ''}`}>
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
          choices={confirming.choices}
          onConfirm={choice => { setConfirming(null); confirming.run(choice); }}
          onCancel={() => setConfirming(null)}
        />
      )}
      <Header
        reviewing={reviewing}
        entering={entering}
        loading={loading}
        onScan={file => openImport({ file, corners: null })}
        onGenerate={() => setConfirming({ ...GENERATE, run: fetchGrid })}
        onEnter={() => setConfirming({ ...ENTER, run: startEntering })}
        onSolve={solveSudoku}
        onClear={() => setConfirming({ ...CLEAR, run: clearGrid })}
      />
      <div
        className="game"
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
          onInputChange={handleInput}
          onKeyDown={handleCellKeyDown}
          onCellFocus={setSelectedCell}
        />
        <div className="game-side">
          {view && <HintPanel lines={view.lines} onClose={hintLeadsOn ? closeHint : undefined} />}
          {entering && (
            <div className="note">
              <div role="status">
                <p className="note-text">Type in the printed digits of your puzzle.</p>
                <p className="note-text">
                  {printedWorkOut
                    ? 'They lead to exactly one solution.'
                    : 'They do not lead to exactly one solution yet.'}
                </p>
              </div>
            </div>
          )}
          {reviewing && (
            <ReviewControls
              selected={selectedCell && grid[selectedCell.row][selectedCell.col]}
              uncertainCount={grid.flat().filter(cell => cell.uncertain).length}
              worksOut={printedWorkOut}
              onTogglePrinted={() => togglePrinted(selectedCell.row, selectedCell.col)}
              onAdjustCorners={comparing && lastImport ? () => openImport(lastImport) : undefined}
            />
          )}
          <NumberPad
            grid={grid}
            onInput={handlePadInput}
            disabled={!selectedCell || isLocked(selectedCell.row, selectedCell.col)}
            main={mainAction()}
            onUndo={undo}
            canUndo={canUndo}
            noting={noting}
            onNotes={playing ? () => setNotesOn(!notesOn) : undefined}
          />
        </div>
      </div>
    </div>
  );
}

export default SudokuGrid;
