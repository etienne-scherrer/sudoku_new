import React from 'react';

function ReviewControls({ selected, uncertainCount, worksOut, onTogglePrinted, onAdjustCorners, onDone }) {
  const canToggle = Boolean(selected?.value);

  return (
    <div>
      {!worksOut && (
        <p className="side-text side-warning" role="status">
          The printed digits do not lead to exactly one solution. Some are misread, or mixed up with handwritten ones.
          {onAdjustCorners && ' If the photo does not show exactly the grid, adjust the corners.'}
        </p>
      )}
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
