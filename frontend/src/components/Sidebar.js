import React from 'react';
import { NavLink } from 'react-router-dom';
import classNames from 'classnames';

const navItems = [
  { to: '/generate', label: 'Video Generator' },
  { to: '/upload', label: 'Upload Videos' },
  { to: '/queue', label: 'Upload Queue' },
  { to: '/config', label: 'Configuration' },
  { to: '/backgrounds', label: 'Background Videos' },
  { to: '/music', label: 'Music Management' },
  { to: '/compilation', label: 'Video Compilation' },
  { to: '/library', label: 'Video Library' },
  { to: '/logs', label: 'System Logs' },
  { to: '/diagnostics', label: 'Diagnostics' },
  { to: '/testing', label: 'Testing' },
  { to: '/settings', label: 'Settings / Profile' },
];

const Sidebar = ({ isOpen = false, onNavigate }) => {
  return (
    <aside className={classNames('app-sidebar', { open: isOpen })}>
      <ul className="sidebar-nav">
        {navItems.map((item) => (
          <li key={item.to} className="sidebar-nav-item">
            <NavLink
              to={item.to}
              className={({ isActive }) => classNames('sidebar-nav-link', { active: isActive })}
              onClick={() => onNavigate?.()}
              end={item.to === '/'}
            >
              {item.label}
            </NavLink>
          </li>
        ))}
      </ul>
    </aside>
  );
};

export default Sidebar;
