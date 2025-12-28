import React, { useState } from 'react';
import { useLocation } from 'react-router-dom';
import ThemeToggle from './ThemeToggle';
import ConnectionStatus from './ConnectionStatus';
import { shutdownServer } from '../api/system';

const Navbar = ({ theme, onToggleTheme, onToggleSidebar }) => {
  const location = useLocation();
  const [shuttingDown, setShuttingDown] = useState(false);

  const displayApiUrl =
    process.env.REACT_APP_API_URL ||
    (process.env.NODE_ENV === 'production' && typeof window !== 'undefined'
      ? window.location.origin
      : 'http://localhost:8000');

  const getPageTitle = (path) => {
    const titles = {
      '/': 'Dashboard',
      '/generate': 'Video Generation',
      '/upload': 'Upload / Posting',
      '/config': 'Configuration',
      '/library': 'Video Library',
      '/queue': 'Queue',
      '/settings': 'Settings / Profile',
      '/logs': 'Logs / Diagnostics',
      '/changelog': 'Changelog',
      '/diagnostics': 'Diagnostics',
    };
    return titles[path] || 'VideoMaker2';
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

  return (
    <div className="app-navbar">
      <div className="navbar-left">
        <button className="btn btn-secondary navbar-menu-btn" type="button" onClick={onToggleSidebar}>
          Menu
        </button>
        <div className="navbar-logo">VideoMaker2</div>
        <div className="navbar-breadcrumb">{getPageTitle(location.pathname)}</div>
      </div>
      <div className="navbar-right" style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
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
        <ThemeToggle theme={theme} onToggle={onToggleTheme} />
      </div>
    </div>
  );
};

export default Navbar;
