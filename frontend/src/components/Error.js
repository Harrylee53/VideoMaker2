import React from 'react';

const Error = ({ title = 'Something went wrong', message, onRetry }) => {
  return (
    <div className="card">
      <div className="card-header">
        <h3 className="card-title" style={{ color: 'var(--error-color)' }}>{title}</h3>
        {onRetry && (
          <button className="btn btn-secondary" onClick={onRetry}>
            Retry
          </button>
        )}
      </div>
      <div style={{ color: 'var(--text-secondary)' }}>{message || 'Please try again.'}</div>
    </div>
  );
};

export default Error;
