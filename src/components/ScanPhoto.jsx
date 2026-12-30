import React from 'react';

// The photo is cut out along the grid, so each cell covers a ninth of its width and height
const placeOf = (row, col) => ({ top: `${(row / 9) * 100}%`, left: `${(col / 9) * 100}%` });

function ScanPhoto({ photo, grid, selectedCell }) {
  return (
    <div className="scan-photo">
      <img src={photo} alt="Your photo" />
      {grid.flatMap((row, r) =>
        row.map((cell, c) =>
          cell.uncertain && <span key={`${r}-${c}`} className="scan-mark" style={placeOf(r, c)} />
        )
      )}
      {selectedCell && (
        <span className="scan-mark selected" style={placeOf(selectedCell.row, selectedCell.col)} />
      )}
    </div>
  );
}

export default ScanPhoto;
