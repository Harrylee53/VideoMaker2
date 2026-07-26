import React, { useEffect, useState } from 'react';
import { getSystemPaths, getSystemStatus } from '../api/system';
import Loading from '../components/Loading';
import SystemControls from '../components/SystemControls';

const SettingsSystemOverview = () => {
  const [status, setStatus] = useState(null);
  const [paths, setPaths] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    Promise.all([getSystemStatus(), getSystemPaths()])
      .then(([statusResponse, pathResponse]) => { setStatus(statusResponse.data); setPaths(pathResponse.data); })
      .catch((requestError) => setError(requestError.response?.data?.detail || requestError.message || 'System status could not be loaded.'))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <Loading message="Loading system overview..." />;
  const builtAt = status?.built_at
    ? new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(status.built_at))
    : 'Not packaged';
  return (
    <section className="settings-panel settings-system-overview" aria-label="System overview">
      <div className="settings-panel-intro"><div><h2>System overview</h2><p>Check the running service and important local paths. Logs and diagnostics have their own entries in the Settings navigator.</p></div></div>
      {error && <div className="alert alert-danger" role="alert">{error}</div>}
      <div className="system-status-grid">
        <article><span className={`connection-dot ${status?.status === 'running' ? 'ready' : ''}`} /><div><small>Backend</small><strong>{status?.status || 'Unknown'}</strong></div></article>
        <article><div><small>Edition</small><strong>{status?.display || status?.version || 'Unknown'}</strong></div></article>
        <article><div><small>Built</small><strong>{builtAt}</strong></div></article>
        <article className="path-card"><div><small>Results folder</small><strong title={paths?.results_dir}>{paths?.results_dir || 'Unavailable'}</strong></div></article>
        <article className="path-card"><div><small>Configuration</small><strong title={paths?.config_path}>{paths?.config_path || 'Unavailable'}</strong></div></article>
      </div>
      <div className="advanced-system-warning" role="note"><strong>Advanced System</strong><span> The controls below interrupt running work and always require confirmation.</span></div>
      <details className="settings-danger-disclosure"><summary>Show disruptive server controls</summary><SystemControls /></details>
    </section>
  );
};

export default SettingsSystemOverview;
