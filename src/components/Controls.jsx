import React, { useRef } from 'react';

function Controls({ onHint, onClear, onGenerate, onSolve, onImport, loading }) {
  const fileInputRef = useRef(null);

  const handleFileChange = (e) => {
    const file = e.target.files[0];
    if (file) {
      onImport(file);
      e.target.value = '';
    }
  };

  return (
    <div className="button-container">
      {/* With images alone, Chrome on Android 14 and later leaves out the camera. The second type does not exist. */}
      <input
        type="file"
        accept="image/*,android/allowCamera"
        ref={fileInputRef}
        onChange={handleFileChange}
        style={{ display: 'none' }}
      />
      <button className="btn btn-solve btn-hint" onClick={onHint} disabled={loading}>
        Hint
      </button>
      <button className="btn btn-clear"onClick={onClear} disabled={loading}>
        Clear
      </button>
      <button className="btn btn-generate" onClick={onGenerate} disabled={loading}>
        Generate
      </button>
      <button className="btn btn-import" onClick={() => fileInputRef.current.click()} disabled={loading}>
        Import
      </button>
      <button className="btn btn-generate" onClick={onSolve}disabled={loading}>
        Solve
      </button>
    </div>
  );
}

export default Controls;
