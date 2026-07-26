import React, { useState, useEffect } from 'react';
import '../styles/configuration.css';

const PRESETS = [
  { value: 'beginner', label: 'Beginner' },
  { value: 'advanced', label: 'Advanced' },
  { value: 'expert', label: 'Expert' },
];

const ConfigHeader = ({
  searchQuery,
  onSearchChange,
  preset,
  onPresetChange,
  onSaveAll,
  onValidate,
  onImport,
  onExport,
  onReload,
  isModified,
  validationScore,
  theme,
  onThemeToggle,
}) => {
  const [inputValue, setInputValue] = useState(searchQuery);

  useEffect(() => {
    setInputValue(searchQuery);
  }, [searchQuery]);

  useEffect(() => {
    const timer = setTimeout(() => {
      if (inputValue !== searchQuery) {
        onSearchChange(inputValue);
      }
    }, 300);

    return () => clearTimeout(timer);
  }, [inputValue, searchQuery, onSearchChange]);

  const handleClearSearch = () => {
    setInputValue('');
    onSearchChange('');
  };

  const getScoreColor = () => {
    if (validationScore == null) return 'var(--cfg-text-muted)';
    if (validationScore >= 80) return 'var(--cfg-success)';
    if (validationScore >= 50) return 'var(--cfg-warning)';
    return 'var(--cfg-error)';
  };

  const getScoreLabel = () => {
    if (validationScore == null) return 'N/A';
    return `${validationScore}%`;
  };

  return (
    <header className="config-header">
      <div className="config-header-left">
        <h2 className="config-header-title">
          <span className="title-icon">⚙️</span>
          Configuration
        </h2>
        <select
          className="preset-dropdown"
          value={preset}
          onChange={(e) => onPresetChange(e.target.value)}
        >
          {PRESETS.map((p) => (
            <option key={p.value} value={p.value}>
              {p.label}
            </option>
          ))}
        </select>
      </div>

      <div className="config-search-bar">
        <span className="search-icon">🔍</span>
        <input
          type="text"
          placeholder="Search settings..."
          value={inputValue}
          onChange={(e) => setInputValue(e.target.value)}
        />
        {inputValue && (
          <button
            className="search-clear"
            onClick={handleClearSearch}
            type="button"
          >
            ✕
          </button>
        )}
      </div>

      <div className="config-header-actions">
        {validationScore != null && (
          <div className="validation-score">
            <span>Score: {getScoreLabel()}</span>
            <div className="score-bar">
              <div
                className={`score-fill ${validationScore < 50 ? 'error' : validationScore < 80 ? 'warning' : ''}`}
                style={{ width: `${validationScore}%`, background: getScoreColor() }}
              />
            </div>
          </div>
        )}

        <button
          className="btn-primary"
          onClick={onSaveAll}
          disabled={!isModified}
          type="button"
        >
          💾 Save All
        </button>

        <button className="btn-secondary" onClick={onValidate} type="button">
          ✓ Validate
        </button>

        <button className="btn-secondary" onClick={onImport} type="button">
          📥 Import
        </button>

        <button className="btn-secondary" onClick={onExport} type="button">
          📤 Export
        </button>

        <button className="btn-icon" onClick={onReload} type="button" title="Reload">
          🔄
        </button>

        <button
          className="theme-toggle"
          onClick={onThemeToggle}
          type="button"
          title={`Switch to ${theme === 'light' ? 'dark' : 'light'} theme`}
        >
          {theme === 'light' ? '🌙' : '☀️'}
        </button>
      </div>
    </header>
  );
};

export default ConfigHeader;
