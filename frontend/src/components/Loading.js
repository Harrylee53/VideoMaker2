import React from 'react';

const Loading = ({ message = 'Loading...' }) => {
  return (
    <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '16px', padding: '48px' }}>
      <div className="spinner" />
      <div style={{ color: 'var(--text-secondary)' }}>{message}</div>
    </div>
  );
};

export default Loading;
