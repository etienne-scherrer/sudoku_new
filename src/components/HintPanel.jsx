import React from 'react';

function HintPanel({ lines, onClose }) {
  return (
    <div className="note">
      <div role="status">
        {lines.map((line, i) => <p key={i} className="note-text">{line}</p>)}
      </div>
      {onClose && (
        <button type="button" className="link" onClick={onClose}>
          Close
        </button>
      )}
    </div>
  );
}

export default HintPanel;
