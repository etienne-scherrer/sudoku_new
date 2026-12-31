import React, { useEffect, useRef, useState } from 'react';

function Menu({ label, children, disabled }) {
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
    <div className="menu" ref={menuRef} onKeyDown={handleKeyDown}>
      <button
        ref={buttonRef}
        type="button"
        className="btn btn-soft menu-button"
        aria-expanded={open}
        onClick={() => setOpen(!open)}
        disabled={disabled}
      >
        {label}
        <svg viewBox="0 0 12 12" width="11" height="11" aria-hidden="true">
          <path d="M2 4.5 6 8.5 10 4.5" />
        </svg>
      </button>
      {open && (
        <div className="menu-items" onClick={() => setOpen(false)}>
          {children}
        </div>
      )}
    </div>
  );
}

export default Menu;
