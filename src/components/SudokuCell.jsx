import React from 'react';

function SudokuCell({ value, isPrinted, isLocked, isUncertain, isConflict, isPeer, isSameValue, isSelected, isHintArea, isHintCell, isHintTarget, onChange, onKeyDown, onFocus, row, col }) {
  const cls = ['sudoku-input'];
  if (isPrinted) cls.push('printed');
  if (isUncertain) cls.push('uncertain');
  if (isHintTarget) cls.push('hint-target');
  if (isSelected) cls.push('selected');
  else if (isConflict) cls.push('conflict');
  else if (isHintCell) cls.push('hint-cell');
  else if (isHintArea) cls.push('hint-area');
  else if (isSameValue) cls.push('same-value');
  else if (isPeer) cls.push('peer');

  return (
    <td className="sudoku-cell">
      <input
        type="text"
        inputMode="none"
        className={cls.join(' ')}
        value={value}
        onChange={e => onChange(e.target.value, row, col)}
        onKeyDown={e => onKeyDown(e, row, col)}
        onFocus={() => onFocus({ row, col })}
        readOnly={isLocked}
        maxLength="1"
        aria-label={`Row ${row + 1} Column ${col + 1}${isUncertain ? ', uncertain' : ''}`}
        data-row={row}
        data-col={col}
      />
    </td>
  );
}

export default SudokuCell;
