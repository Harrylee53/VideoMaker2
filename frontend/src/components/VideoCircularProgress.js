import React, { useMemo } from 'react';

const getStatusColor = (status) => {
  const map = {
    processing: 'var(--accent-color)',
    waiting: 'var(--text-secondary)',
    completed: 'var(--success-color)',
    error: 'var(--error-color)',
    cancelled: 'var(--warning-color)',
  };

  return map[status] || 'var(--accent-color)';
};

const VideoCircularProgress = ({ percentage = 0, status = 'waiting' }) => {
  const size = 80;
  const strokeWidth = 6;
  const radius = (size - strokeWidth) / 2;
  const circumference = 2 * Math.PI * radius;

  const clamped = Math.max(0, Math.min(100, Number(percentage) || 0));
  const dashOffset = useMemo(
    () => circumference * (1 - clamped / 100),
    [circumference, clamped]
  );

  const color = getStatusColor(status);

  return (
    <div className="circular-progress" aria-label={`Progress ${Math.round(clamped)}%`}>
      <svg width={size} height={size} className="progress-ring">
        <circle
          className="progress-ring-bg"
          stroke="var(--border-color)"
          fill="transparent"
          strokeWidth={strokeWidth}
          r={radius}
          cx={size / 2}
          cy={size / 2}
        />
        <circle
          className="progress-ring-fg"
          stroke={color}
          fill="transparent"
          strokeWidth={strokeWidth}
          strokeLinecap="round"
          strokeDasharray={`${circumference} ${circumference}`}
          strokeDashoffset={dashOffset}
          r={radius}
          cx={size / 2}
          cy={size / 2}
        />
      </svg>
      <div className="progress-text">{Math.round(clamped)}%</div>
    </div>
  );
};

export default VideoCircularProgress;
