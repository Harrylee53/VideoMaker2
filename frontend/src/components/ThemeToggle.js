import React from 'react';
import { THEME } from '../utils/constants';

const ThemeToggle = ({ theme, onToggleTheme }) => {
  const isDark = theme === THEME.DARK;

  return (
    <button
      className="theme-switch"
      onClick={onToggleTheme}
      type="button"
      role="switch"
      aria-checked={isDark}
      aria-label={`Use ${isDark ? 'light' : 'dark'} theme`}
      title={`Use ${isDark ? 'light' : 'dark'} theme`}
    >
      <span className="theme-switch-track" aria-hidden="true">
        <svg className="theme-switch-icon theme-switch-sun" viewBox="0 0 24 24">
          <circle cx="12" cy="12" r="3.5" />
          <path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M4.93 19.07l1.41-1.41M17.66 6.34l1.41-1.41" />
        </svg>
        <svg className="theme-switch-icon theme-switch-moon" viewBox="0 0 24 24">
          <path d="M20.2 15.4A8.5 8.5 0 0 1 8.6 3.8 8.5 8.5 0 1 0 20.2 15.4Z" />
        </svg>
        <span className="theme-switch-thumb" />
      </span>
      <span className="theme-switch-label">{isDark ? 'Dark' : 'Light'}</span>
    </button>
  );
};

export default ThemeToggle;
