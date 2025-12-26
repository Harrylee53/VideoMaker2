import React, { useState } from 'react';

const Diagnostics = () => {
  const [running, setRunning] = useState(false);

  return (
    <div>
      <div className="page-header">
        <h1 className="page-title">Diagnostics</h1>
        <p className="page-description">Run system diagnostics and review results</p>
      </div>

      <div className="card" style={{ marginBottom: '16px' }}>
        <div className="card-header">
          <h3 className="card-title">Run Diagnostics</h3>
          <div style={{ display: 'flex', gap: '8px' }}>
            <button
              className="btn btn-primary"
              disabled={running}
              onClick={() => {
                setRunning(true);
                window.setTimeout(() => setRunning(false), 1500);
              }}
            >
              {running ? 'Running…' : 'Run'}
            </button>
            <button className="btn btn-secondary">Download Results</button>
          </div>
        </div>
        <div className="text-secondary">
          This page will connect to the backend diagnostics endpoints and stream live updates via WebSocket.
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <h3 className="card-title">Results</h3>
        </div>
        <div className="text-secondary">No diagnostic run yet.</div>
      </div>
    </div>
  );
};

export default Diagnostics;
