import React from 'react';
import './Modal.css';

// Confirmed with the one `action`, or by picking one of the `choices`
function ConfirmModal({ title, text, action, choices, onConfirm, onCancel }) {
  return (
    <div
      className="modal-overlay"
      onClick={onCancel}
      onKeyDown={e => { if (e.key === 'Escape') onCancel(); }}
    >
      <div
        className="modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="confirm-title"
        aria-describedby="confirm-text"
        onClick={e => e.stopPropagation()}
      >
        <h2 id="confirm-title" className="modal-title">{title}</h2>
        <p id="confirm-text" className="modal-text">{text}</p>
        {choices && (
          <div className="modal-choices">
            {choices.map(({ label, value }) => (
              <button key={value} onClick={() => onConfirm(value)} className="btn btn-soft">{label}</button>
            ))}
          </div>
        )}
        <div className="modal-actions">
          {/* Focused first, so that a hasty Enter destroys nothing */}
          <button onClick={onCancel} className="btn btn-soft" autoFocus>Cancel</button>
          {action && <button onClick={() => onConfirm()} className="btn btn-danger">{action}</button>}
        </div>
      </div>
    </div>
  );
}

export default ConfirmModal;
