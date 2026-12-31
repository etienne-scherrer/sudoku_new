import React, { useEffect, useRef, useState } from 'react';

function MoreMenu({ children, disabled }) {
  const [open, setOpen] = useState(false);
  const menuRef = useRef(null);
  const buttonRef = useRef(null);

  // Not on blur: Safari does not focus a button that is clicked
  useEffect(() => {
    if (!open) return;
    const closeOutside = e => {
      if (!menuRef.current.contains(e.target)) setOpen(false);
    };
    document.addEventListener('pointerdown', closeOutside);
    return () => document.removeEventListener('pointerdown', closeOutside);
  }, [open]);

  const handleKeyDown = e => {
    if (e.key !== 'Escape' || !open) return;
    setOpen(false);
    buttonRef.current.focus();
  };

  return (
    <div className="more-menu" ref={menuRef} onKeyDown={handleKeyDown}>
      <button
        ref={buttonRef}
        className="btn btn-quiet more-button"
        aria-expanded={open}
        onClick={() => setOpen(!open)}
        disabled={disabled}
      >
        Menu
        <svg viewBox="0 0 12 12" width="12" height="12" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <path d="M2 4.5 6 8.5 10 4.5" />
        </svg>
      </button>
      {open && (
        <div className="more-items" onClick={() => setOpen(false)}>
          {children}
        </div>
      )}
    </div>
  );
}

export default MoreMenu;
