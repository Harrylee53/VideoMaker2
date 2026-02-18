import React, { useState } from 'react';
import { useLocation } from 'react-router-dom';
import ThemeToggle from './ThemeToggle';
import ConnectionStatus from './ConnectionStatus';
import BuildProgressModal from './BuildProgressModal';
import NotificationBell from './NotificationBell';
import { shutdownServer, buildAndRestart } from '../api/system';

const Navbar = ({ theme, onToggleTheme, onToggleSidebar }) => {
  const location = useLocation();
  const [shuttingDown, setShuttingDown] = useState(false);
  const [building, setBuilding] = useState(false);
  const [showBuildProgress, setShowBuildProgress] = useState(false);

  const displayApiUrl =
    process.env.REACT_APP_API_URL ||
    (process.env.NODE_ENV === 'production' && typeof window !== 'undefined'
      ? window.location.origin
      : 'http://localhost:8000');

  const getPageTitle = (path) => {
    const titles = {
      '/': 'Dashboard',
      '/generate': 'Video Generator',
      '/upload': 'Upload / Posting',
      '/config': 'Configuration',
      '/library': 'Video Library',
      '/queue': 'Queue',
      '/logs': 'Logs / Diagnostics',
      '/changelog': 'Changelog',
      '/diagnostics': 'Diagnostics',
    };
    return titles[path] || 'Content Creator';
  };

  const handleShutdown = async () => {
    if (shuttingDown) return;

    const confirmed = window.confirm('Are you sure you want to shutdown the backend server?');
    if (!confirmed) return;

    try {
      setShuttingDown(true);
      await shutdownServer();
      window.alert('Shutdown initiated successfully. The server will stop shortly.');
    } catch (err) {
      console.error('Shutdown failed:', err);
      window.alert(err.response?.data?.detail || err.response?.data?.message || err.message || 'Shutdown failed');
    } finally {
      setShuttingDown(false);
    }
  };

  const handleBuildRestart = async () => {
    if (building) return;

    const confirmed = window.confirm('This will build the latest version and restart the server. Continue?');
    if (!confirmed) return;

    try {
      setBuilding(true);
      setShowBuildProgress(true);
      await buildAndRestart();
      // The progress will be shown via WebSocket updates
      // Don't close the modal here - wait for the server to restart
    } catch (err) {
      console.error('Build and restart failed:', err);
      window.alert(err.response?.data?.detail || err.response?.data?.message || err.message || 'Build failed');
      setBuilding(false);
      setShowBuildProgress(false);
    }
  };

  const handleBuildProgressClose = () => {
    setShowBuildProgress(false);
    setBuilding(false);
  };

  const handleBuildProgressComplete = () => {
    // Server is restarting, the modal will show success
    // The user will need to refresh the page manually
    setBuilding(false);
  };

  const handleBuildProgressError = (errorMessage) => {
    setBuilding(false);
    // Error is already shown in the modal
  };

  return (
    <div className="app-navbar">
      <div className="navbar-left">
        <button className="btn btn-secondary navbar-menu-btn" type="button" onClick={onToggleSidebar}>
          Menu
        </button>
        <div className="navbar-logo">Content Creator</div>
        <div className="navbar-breadcrumb">{getPageTitle(location.pathname)}</div>
      </div>
      <div className="navbar-right" style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
        <NotificationBell />
        <ConnectionStatus />
        <span className="badge badge-info" title="Backend URL">
          API: {displayApiUrl}
        </span>
        <button
          className="btn btn-secondary"
          type="button"
          onClick={handleShutdown}
          disabled={shuttingDown}
          title="Shutdown backend server"
        >
          {shuttingDown ? 'Shutting down...' : 'Shutdown'}
        </button>
        <button
          className="btn btn-warning"
          type="button"
          onClick={handleBuildRestart}
          disabled={building}
          title="Build latest version and restart server"
        >
          {building ? 'Building...' : 'Build & Restart'}
        </button>
        <ThemeToggle theme={theme} onToggleTheme={onToggleTheme} />
      </div>
      
      <BuildProgressModal
        isOpen={showBuildProgress}
        onClose={handleBuildProgressClose}
        onComplete={handleBuildProgressComplete}
        onError={handleBuildProgressError}
      />
    </div>
  );
};

export default Navbar;
