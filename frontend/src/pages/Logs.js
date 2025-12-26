import React, { useState } from 'react';

const Logs = () => {
  const [autoScroll, setAutoScroll] = useState(true);

  return (
    <div>
      <div className="page-header">
        <h1 className="page-title">Logs</h1>
        <p className="page-description">View and filter system logs (real-time WebSocket updates in Phase 4)</p>
      </div>

      <div className="card" style={{ marginBottom: '16px' }}>
        <div className="card-header">
          <h3 className="card-title">Controls</h3>
          <div style={{ display: 'flex', gap: '8px' }}>
            <button className="btn btn-secondary">Download</button>
          </div>
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '16px' }}>
          <div className="form-group">
            <label className="form-label">Level</label>
            <select className="select" defaultValue="all">
              <option value="all">All</option>
              <option value="info">Info</option>
              <option value="warning">Warning</option>
              <option value="error">Error</option>
              <option value="success">Success</option>
            </select>
          </div>

          <div className="form-group">
            <label className="form-label">Search</label>
            <input className="input" placeholder="Search logs..." />
          </div>

          <div className="form-group">
            <label className="form-label">Auto-scroll</label>
            <label style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
              <input type="checkbox" checked={autoScroll} onChange={(e) => setAutoScroll(e.target.checked)} />
              {autoScroll ? 'On' : 'Off'}
            </label>
          </div>
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <h3 className="card-title">Log Stream</h3>
        </div>

        <div
          style={{
            fontFamily: 'monospace',
            fontSize: '0.875rem',
            background: 'var(--bg-primary)',
            border: '1px solid var(--border-color)',
            borderRadius: 'var(--radius-md)',
            padding: '16px',
            minHeight: '300px',
          }}
        >
          <div className="text-secondary">Waiting for live logs…</div>
        </div>
      </div>
    </div>
  );
};

export default Logs;
