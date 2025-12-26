import React, { useEffect } from 'react';

export const Toast = ({ title, message, type = 'info', onClose, duration = 4000 }) => {
  useEffect(() => {
    if (!duration) return undefined;
    const timer = window.setTimeout(() => {
      onClose?.();
    }, duration);
    return () => window.clearTimeout(timer);
  }, [duration, onClose]);

  const typeClass = {
    success: 'badge-success',
    warning: 'badge-warning',
    error: 'badge-error',
    info: 'badge-info',
  }[type] || 'badge-info';

  return (
    <div className="toast">
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '12px' }}>
        <div>
          <div className="toast-title">{title}</div>
          <div className="toast-message">{message}</div>
        </div>
        <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'flex-end', gap: '8px' }}>
          <span className={`badge ${typeClass}`}>{type.toUpperCase()}</span>
          <button className="btn btn-secondary" onClick={onClose} style={{ padding: '6px 10px' }}>
            Close
          </button>
        </div>
      </div>
    </div>
  );
};

export const ToastContainer = ({ children }) => {
  return <div className="toast-container">{children}</div>;
};
