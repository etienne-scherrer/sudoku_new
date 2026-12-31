import React from 'react';
import './Modal.css';

function ConfirmModal({ title, text, action, onConfirm, onCancel }) {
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
        <div className="modal-actions">
          {/* Focused first, so that a hasty Enter destroys nothing */}
          <button onClick={onCancel} className="btn btn-generate" autoFocus>Cancel</button>
          <button onClick={onConfirm} className="btn btn-danger">{action}</button>
        </div>
      </div>
    </div>
  );
}

export default ConfirmModal;
