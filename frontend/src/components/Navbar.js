import React from 'react';
import { useLocation } from 'react-router-dom';
import ThemeToggle from './ThemeToggle';
import ConnectionStatus from './ConnectionStatus';

const Navbar = ({ theme, onToggleTheme, onToggleSidebar }) => {
  const location = useLocation();

  const getPageTitle = (path) => {
    const titles = {
      '/': 'Dashboard',
      '/upload': 'Upload',
      '/queue': 'Queue',
      '/settings': 'Settings',
      '/logs': 'Logs',
      '/changelog': 'Changelog',
      '/diagnostics': 'Diagnostics',
    };
    return titles[path] || 'VideoMaker2';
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
          API: {process.env.REACT_APP_API_URL || 'http://localhost:8000'}
        </span>
        <ThemeToggle theme={theme} onToggle={onToggleTheme} />
      </div>
    </div>
  );
};

export default Navbar;
