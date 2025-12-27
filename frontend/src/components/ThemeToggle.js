import React from 'react';
import { THEME } from '../utils/constants';

const ThemeToggle = ({ theme, onToggle }) => {
  return (
    <button
      className="btn btn-secondary"
      onClick={onToggle}
      type="button"
      title={`Switch to ${theme === THEME.DARK ? 'light' : 'dark'} theme`}
    >
      {theme === THEME.DARK ? '☀️' : '🌙'}
    </button>
  );
};

export default ThemeToggle;
