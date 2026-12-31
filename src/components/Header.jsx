import React, { useRef } from 'react';
import Menu from './Menu';

function Header({ reviewing, entering, loading, onScan, onGenerate, onEnter, onSolve, onClear }) {
  const fileInputRef = useRef(null);

  const handleFileChange = (e) => {
    const file = e.target.files[0];
    if (file) {
      onScan(file);
      e.target.value = '';
    }
  };

  return (
    <header className="game-header">
      <h1>Sudoku</h1>
      {/* With images alone, Chrome on Android 14 and later leaves out the camera. The second type does not exist. */}
      <input
        type="file"
        accept="image/*,android/allowCamera"
        ref={fileInputRef}
        onChange={handleFileChange}
        style={{ display: 'none' }}
      />
      {!reviewing && (
        <div className="menus">
          <Menu label="New puzzle" disabled={loading}>
            <button type="button" className="menu-item" onClick={() => fileInputRef.current.click()}>
              Scan a photo
            </button>
            <button type="button" className="menu-item" onClick={onGenerate}>
              Generate a puzzle
            </button>
            <button type="button" className="menu-item" onClick={onEnter}>
              Enter by hand
            </button>
          </Menu>
          {!entering && (
            <Menu label="Menu" disabled={loading}>
              <button type="button" className="menu-item" onClick={onSolve}>
                Solve
              </button>
              <button type="button" className="menu-item" onClick={onClear}>
                Clear
              </button>
            </Menu>
          )}
        </div>
      )}
    </header>
  );
}

export default Header;
