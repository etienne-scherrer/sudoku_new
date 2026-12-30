import React from 'react';

function ReviewControls({ selected, uncertainCount, onTogglePrinted, onDone }) {
  const canToggle = Boolean(selected?.value);

  return (
    <div>
      <p className="side-text">
        Check the digits against your puzzle.
        {uncertainCount === 1 && ' 1 uncertain cell is marked in yellow.'}
        {uncertainCount > 1 && ` ${uncertainCount} uncertain cells are marked in yellow.`}
      </p>
      <div className="button-container">
        <button
          type="button"
          className="btn btn-generate"
          aria-disabled={!canToggle}
          // Keeps the focus, and with it the selection, on the cell
          onMouseDown={e => e.preventDefault()}
          onClick={() => { if (canToggle) onTogglePrinted(); }}
        >
          {selected?.readOnly ? 'Mark as handwritten' : 'Mark as printed'}
        </button>
        <button type="button" className="btn btn-solve" onClick={onDone}>
          Done
        </button>
      </div>
    </div>
  );
}

export default ReviewControls;
