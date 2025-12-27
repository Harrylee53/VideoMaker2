import React from 'react';
import { useWebSocket } from '../hooks/useWebSocket';

const ConnectionStatus = () => {
  const { connected } = useWebSocket('/ws/status', { autoConnect: true, reconnect: true });

  return (
    <span
      title={connected ? 'Real-time updates connected' : 'Real-time updates disconnected'}
      style={{ display: 'inline-flex', alignItems: 'center', gap: '6px' }}
    >
      <span
        style={{
          width: '8px',
          height: '8px',
          borderRadius: '50%',
          background: connected ? 'var(--success-color)' : 'var(--error-color)',
          display: 'inline-block',
        }}
      />
      <span className={`badge ${connected ? 'badge-success' : 'badge-error'}`}>
        {connected ? 'Real-time: Connected' : 'Real-time: Disconnected'}
      </span>
    </span>
  );
};

export default ConnectionStatus;
