import React from 'react';
import { Link, useLocation } from 'react-router-dom';
import ThemeToggle from './ThemeToggle';
import ConnectionStatus from './ConnectionStatus';
import NotificationBell from './NotificationBell';
import VersionBadge from './VersionBadge';

const Navbar = ({ theme, onToggleTheme, onToggleSidebar, sidebarOpen = false }) => {
  const location = useLocation();
  const section = location.pathname.split('/')[1];
  const titles = { '': 'Dashboard', setup: 'Setup', create: 'Create', review: 'Review', library: 'Library', publish: 'Publish', assets: 'Assets', settings: 'Settings', help: 'Help' };
  return (
    <div className="app-navbar">
      <div className="navbar-left">
        <button className="btn btn-secondary navbar-menu-btn" type="button" onClick={onToggleSidebar} aria-label="Toggle navigation" aria-expanded={sidebarOpen} aria-controls="primary-sidebar">Menu</button>
        <div className="navbar-logo">Content Creator</div>
        <div className="navbar-breadcrumb">{titles[section] || 'Content Creator'}</div>
      </div>
      <div className="navbar-right">
        <VersionBadge />
        <Link className="btn btn-secondary navbar-help" to="/help">Help & tutorials</Link>
        <NotificationBell />
        <ConnectionStatus />
        <ThemeToggle theme={theme} onToggleTheme={onToggleTheme} />
      </div>
    </div>
  );
};

export default Navbar;
