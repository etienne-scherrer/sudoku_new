import React from 'react';

function ReviewControls({ selected, onTogglePrinted, onDone }) {
  const canToggle = Boolean(selected?.value);

  return (
    <div className="review">
      <p className="review-text">
        Check the scan against your puzzle. Dashed cells are uncertain.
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
