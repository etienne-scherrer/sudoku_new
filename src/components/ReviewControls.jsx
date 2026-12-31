import React from 'react';

function ReviewControls({ selected, uncertainCount, onTogglePrinted, onAdjustCorners, onDone }) {
  const canToggle = Boolean(selected?.value);

  return (
    <div>
      <p className="side-text">
        Check the digits against your puzzle
        {uncertainCount > 0 && `, above all the ${uncertainCount} ${uncertainCount === 1 ? 'cell' : 'cells'} marked in yellow`}.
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
        {onAdjustCorners && (
          <button type="button" className="btn btn-generate" onClick={onAdjustCorners}>
            Adjust corners
          </button>
        )}
        <button type="button" className={`btn btn-solve${onAdjustCorners ? ' btn-hint' : ''}`} onClick={onDone}>
          Done
        </button>
      </div>
    </div>
  );
}

export default ReviewControls;
