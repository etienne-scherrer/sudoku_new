import React from 'react';

function HintPanel({ view, onNext, onFill, onReview, onClose }) {
  return (
    <div>
      <div role="status">
        {view.lines.map((line, i) => <p key={i} className="side-text">{line}</p>)}
      </div>
      <div className="button-container">
        <button type="button" className="btn btn-generate" onClick={onClose}>
          Close
        </button>
        {view.next && (
          <button type="button" className="btn btn-solve" onClick={onNext}>
            {view.next}
          </button>
        )}
        {view.fill && (
          <button type="button" className="btn btn-solve" onClick={onFill}>
            Fill it in
          </button>
        )}
        {view.review && (
          <button type="button" className="btn btn-solve" onClick={onReview}>
            Check the scan
          </button>
        )}
      </div>
    </div>
  );
}

export default HintPanel;
