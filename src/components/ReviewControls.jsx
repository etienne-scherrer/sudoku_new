import React from 'react';

function ReviewControls({ selected, uncertainCount, worksOut, onTogglePrinted, onAdjustCorners }) {
  const canToggle = Boolean(selected?.value);

  return (
    <div className="review">
      {!worksOut && (
        <p className="note-text warning" role="status">
          The printed digits do not lead to exactly one solution. Some are misread, or mixed up with handwritten ones.
          {onAdjustCorners && ' If the photo does not show exactly the grid, adjust the corners.'}
        </p>
      )}
      <p className="note-text">
        Check the digits against your puzzle
        {uncertainCount > 0 && `, above all the ${uncertainCount} ${uncertainCount === 1 ? 'cell' : 'cells'} marked in yellow`}.
      </p>
      <div className="review-actions">
        <button
          type="button"
          className="btn btn-soft"
          aria-disabled={!canToggle}
          // Keeps the focus, and with it the selection, on the cell
          onMouseDown={e => e.preventDefault()}
          onClick={() => { if (canToggle) onTogglePrinted(); }}
        >
          {selected?.readOnly ? 'Mark as handwritten' : 'Mark as printed'}
        </button>
        {onAdjustCorners && (
          <button type="button" className="btn btn-soft" onClick={onAdjustCorners}>
            Adjust corners
          </button>
        )}
      </div>
    </div>
  );
}

export default ReviewControls;
