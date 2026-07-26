import React, { useEffect, useState } from 'react';
import {
  backupUserData,
  getSystemPaths,
  getSystemStatus,
  restoreUserData,
} from '../api/system';
import Loading from '../components/Loading';
import SystemControls from '../components/SystemControls';

const SettingsSystemOverview = () => {
  const [status, setStatus] = useState(null);
  const [paths, setPaths] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [backupMessage, setBackupMessage] = useState('');
  const [restorePath, setRestorePath] = useState('');
  const [working, setWorking] = useState(false);

  useEffect(() => {
    Promise.all([getSystemStatus(), getSystemPaths()])
      .then(([statusResponse, pathResponse]) => { setStatus(statusResponse.data); setPaths(pathResponse.data); })
      .catch((requestError) => setError(requestError.response?.data?.detail || requestError.message || 'System status could not be loaded.'))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <Loading message="Loading system overview..." />;
  const createBackup = async () => {
    setWorking(true);
    setError('');
    try {
      const response = await backupUserData();
      setBackupMessage(`Backup created: ${response.data.backup_file}`);
    } catch (requestError) {
      setError(requestError.response?.data?.detail || requestError.message || 'Backup failed.');
    } finally {
      setWorking(false);
    }
  };
  const restoreBackup = async () => {
    if (!restorePath.trim()) {
      setError('Enter the full path to a VideoMaker2 backup.');
      return;
    }
    if (!window.confirm('Restore this backup? A pre-restore recovery backup will be created first.')) return;
    setWorking(true);
    setError('');
    try {
      const response = await restoreUserData(restorePath.trim());
      setBackupMessage(`Restore complete. Recovery copy: ${response.data.pre_restore_backup}. Restart VideoMaker2 to load it.`);
    } catch (requestError) {
      setError(requestError.response?.data?.detail || requestError.message || 'Restore failed.');
    } finally {
      setWorking(false);
    }
  };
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
        <article className="path-card"><div><small>Catalogue &amp; history</small><strong title={paths?.data_dir}>{paths?.data_dir || 'Unavailable'}</strong></div></article>
        <article className="path-card"><div><small>Credentials</small><strong title={paths?.secrets_dir}>{paths?.credential_protection || 'Protected local storage'}</strong></div></article>
      </div>
      <section className="card user-data-backup-card" aria-label="Backup and restore">
        <div className="section-heading"><div><h3>Backup and restore</h3><p>Backups go to {paths?.backup_dir || 'your Documents folder'}. They include settings, catalogue/history, and protected credential blobs—not videos or raw secrets.</p></div></div>
        <div className="workflow-actions">
          <button className="btn btn-secondary" type="button" onClick={createBackup} disabled={working}>{working ? 'Working…' : 'Create backup now'}</button>
        </div>
        <label htmlFor="restore-backup-path">Restore from backup file</label>
        <div className="inline-field-action">
          <input id="restore-backup-path" type="text" value={restorePath} onChange={(event) => setRestorePath(event.target.value)} placeholder="C:\Users\you\Documents\VideoMaker2 Backups\VideoMaker2-backup-....zip" />
          <button className="btn btn-secondary" type="button" onClick={restoreBackup} disabled={working}>Restore</button>
        </div>
        {backupMessage && <div className="alert alert-success" role="status">{backupMessage}</div>}
      </section>
      <div className="advanced-system-warning" role="note"><strong>Advanced System</strong><span> The controls below interrupt running work and always require confirmation.</span></div>
      <details className="settings-danger-disclosure"><summary>Show disruptive server controls</summary><SystemControls /></details>
    </section>
  );
};

export default SettingsSystemOverview;
