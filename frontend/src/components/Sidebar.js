import React from 'react';
import { NavLink } from 'react-router-dom';
import classNames from 'classnames';

const navItems = [
  { to: '/', label: 'Dashboard' },
  { to: '/upload', label: 'Upload' },
  { to: '/queue', label: 'Queue' },
  { to: '/settings', label: 'Settings' },
  { to: '/logs', label: 'Logs' },
  { to: '/changelog', label: 'Changelog' },
  { to: '/diagnostics', label: 'Diagnostics' },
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
