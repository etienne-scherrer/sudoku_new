import React, { useRef } from 'react';

const NAMES = ['Top left', 'Top right', 'Bottom right', 'Bottom left'];
const KEY_STEP = 0.005;
const KEYS = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };

const clamp = share => Math.min(1, Math.max(0, share));

// Corners are shares of the width and height, clockwise from the top left
function CornerPicker({ src, corners, onChange }) {
  const areaRef = useRef(null);

  const move = (index, x, y) =>
    onChange(corners.map((corner, i) => (i === index ? [clamp(x), clamp(y)] : corner)));

  const handlePointerMove = (e, index) => {
    if (!e.currentTarget.hasPointerCapture(e.pointerId)) return;
    const area = areaRef.current.getBoundingClientRect();
    move(index, (e.clientX - area.left) / area.width, (e.clientY - area.top) / area.height);
  };

  const handleKeyDown = (e, index) => {
    const step = KEYS[e.key];
    if (!step) return;
    e.preventDefault();
    const [x, y] = corners[index];
    move(index, x + step[0] * KEY_STEP, y + step[1] * KEY_STEP);
  };

  return (
    <div className="corner-picker">
      <div className="corner-area" ref={areaRef}>
        <img src={src} alt="" draggable={false} />
        <svg viewBox="0 0 1 1" preserveAspectRatio="none" aria-hidden="true">
          <polygon points={corners.map(corner => corner.join()).join(' ')} vectorEffect="non-scaling-stroke" />
        </svg>
        {corners.map(([x, y], index) => (
          <button
            key={NAMES[index]}
            type="button"
            className="corner-handle"
            aria-label={`${NAMES[index]} corner`}
            style={{ left: `${x * 100}%`, top: `${y * 100}%` }}
            onPointerDown={e => e.currentTarget.setPointerCapture(e.pointerId)}
            onPointerMove={e => handlePointerMove(e, index)}
            onKeyDown={e => handleKeyDown(e, index)}
          />
        ))}
      </div>
    </div>
  );
}

export default CornerPicker;
