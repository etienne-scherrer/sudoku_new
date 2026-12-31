import React from 'react';

const DIGITS = ['1', '2', '3', '4', '5', '6', '7', '8', '9'];

// Keeps the focus, and with it the selection, on the cell
const keepFocus = e => e.preventDefault();

function NumberPad({ grid, onInput, disabled, main, onUndo, canUndo, noting, onNotes }) {
  // aria-disabled rather than disabled: a disabled button swallows the mousedown,
  // so the tap would take focus away from the grid and drop the selection.
  const press = (value) => { if (!disabled) onInput(value); };
  const left = digit => Math.max(0, 9 - grid.flat().filter(cell => cell.value === digit).length);

  return (
    <div className="pad">
      <div className={`digits${noting ? ' noting' : ''}`} role="group" aria-label="Number pad" onMouseDown={keepFocus}>
        {DIGITS.map(digit => (
          <button
            key={digit}
            type="button"
            className={`digit${left(digit) ? '' : ' used-up'}`}
            aria-label={digit}
            aria-disabled={disabled}
            onClick={() => press(digit)}
          >
            {digit}
            <small>{left(digit)}</small>
          </button>
        ))}
      </div>
      <div className="actions">
        <button type="button" className="btn btn-main" onClick={main.run} disabled={main.disabled}>
          {main.label}
        </button>
        {onNotes && (
          <button type="button" className="btn btn-soft" aria-pressed={noting} onMouseDown={keepFocus} onClick={onNotes}>
            Notes
          </button>
        )}
        <button type="button" className="btn btn-soft" onMouseDown={keepFocus} onClick={onUndo} disabled={!canUndo}>
          Undo
        </button>
        <button
          type="button"
          className="btn btn-soft"
          aria-disabled={disabled}
          onMouseDown={keepFocus}
          onClick={() => press('')}
        >
          Erase
        </button>
      </div>
    </div>
  );
}

export default NumberPad;
