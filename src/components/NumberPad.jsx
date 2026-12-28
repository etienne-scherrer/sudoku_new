import React from 'react';

const DIGITS = ['1', '2', '3', '4', '5', '6', '7', '8', '9'];

function NumberPad({ onInput, disabled }) {
  // aria-disabled rather than disabled: a disabled button swallows the mousedown,
  // so the tap would take focus away from the grid and drop the selection.
  const press = (value) => { if (!disabled) onInput(value); };

  return (
    <div
      className="number-pad"
      role="group"
      aria-label="Number pad"
      onMouseDown={e => e.preventDefault()}
    >
      {DIGITS.map(digit => (
        <button
          key={digit}
          type="button"
          className="pad-key"
          aria-disabled={disabled}
          onClick={() => press(digit)}
        >
          {digit}
        </button>
      ))}
      <button
        type="button"
        className="pad-key"
        aria-label="Erase"
        aria-disabled={disabled}
        onClick={() => press('')}
      >
        ⌫
      </button>
    </div>
  );
}

export default NumberPad;
