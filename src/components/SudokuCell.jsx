import React from 'react';

const DIGITS = ['1', '2', '3', '4', '5', '6', '7', '8', '9'];

function SudokuCell({ value, notes,isPrinted, isLocked, isUncertain, isConflict, isPeer, isSameValue, isSelected, isHintArea, isHintCell, isHintTarget, onChange, onKeyDown, onFocus, row, col }) {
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
        aria-description={notes.length ? `Notes ${[...notes].sort().join(' ')}` : undefined}
        data-row={row}
        data-col={col}
      />
      {notes.length > 0 && (
        <span className="notes" aria-hidden="true">
          {DIGITS.map(digit => <span key={digit}>{notes.includes(digit) && digit}</span>)}
        </span>
      )}
    </td>
  );
}

export default SudokuCell;
