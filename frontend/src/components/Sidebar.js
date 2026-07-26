import React from 'react';
import { NavLink } from 'react-router-dom';
import classNames from 'classnames';

export const navItems = [
  { to: '/create', label: 'Create', description: 'Generate, compile, automate' },
  { to: '/library', label: 'Library', description: 'Review generated videos' },
  { to: '/publish', label: 'Publish', description: 'Prepare and queue' },
  { to: '/assets', label: 'Assets', description: 'Backgrounds and music' },
  { to: '/settings', label: 'Settings', description: 'Configuration and system' },
];

const Sidebar = ({ isOpen = false, onNavigate }) => (
  <aside id="primary-sidebar" className={classNames('app-sidebar', { open: isOpen })} aria-label="Primary navigation">
    <NavLink className="sidebar-home" to="/" onClick={() => onNavigate?.()}>Workflow dashboard</NavLink>
    <ul className="sidebar-nav">
      {navItems.map((item) => (
        <li key={item.to} className="sidebar-nav-item">
          <NavLink to={item.to} className={({ isActive }) => classNames('sidebar-nav-link', { active: isActive })} onClick={() => onNavigate?.()}>
            <span>{item.label}</span><small>{item.description}</small>
          </NavLink>
        </li>
      ))}
    </ul>
  </aside>
);

export default Sidebar;
