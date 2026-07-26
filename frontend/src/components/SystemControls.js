import React, { useState } from 'react';
import BuildProgressModal from './BuildProgressModal';
import { buildAndRestart, shutdownServer } from '../api/system';

const SystemControls = () => {
  const [building, setBuilding] = useState(false);
  const [shuttingDown, setShuttingDown] = useState(false);
  const [showBuildProgress, setShowBuildProgress] = useState(false);
  const [error, setError] = useState('');

  const shutdown = async () => {
    if (!window.confirm('Shut down the backend? Active work will be interrupted.')) return;
    setError('');
    setShuttingDown(true);
    try {
      await shutdownServer();
    } catch (requestError) {
      setError(requestError.response?.data?.detail || requestError.message || 'Shutdown failed.');
    } finally {
      setShuttingDown(false);
    }
  };

  const build = async () => {
    if (!window.confirm('Build the application and restart the backend?')) return;
    setError('');
    setBuilding(true);
    setShowBuildProgress(true);
    try {
      await buildAndRestart();
    } catch (error) {
      setBuilding(false);
      setShowBuildProgress(false);
      setError(error.response?.data?.detail || error.message || 'Build and restart failed.');
    }
  };

  return (
    <div className="card danger-zone">
      <div className="card-header"><h3 className="card-title">Server controls</h3></div>
      <p className="text-secondary">These actions interrupt active work and require confirmation.</p>
      {error && <div className="alert alert-danger" role="alert">{error}</div>}
      <div className="workflow-actions">
        <button className="btn btn-warning" type="button" onClick={build} disabled={building}>
          {building ? 'Building…' : 'Build and restart'}
        </button>
        <button className="btn btn-danger" type="button" onClick={shutdown} disabled={shuttingDown}>
          {shuttingDown ? 'Shutting down…' : 'Shut down backend'}
        </button>
      </div>
      <BuildProgressModal
        isOpen={showBuildProgress}
        onClose={() => { setShowBuildProgress(false); setBuilding(false); }}
        onComplete={() => setBuilding(false)}
        onError={() => setBuilding(false)}
      />
    </div>
  );
};

export default SystemControls;
