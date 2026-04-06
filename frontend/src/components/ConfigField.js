import React, { useState } from 'react';

const ConfigField = ({
  label,
  type = 'text',
  value,
  onChange,
  options = [],
  min,
  max,
  step,
  placeholder,
  helpText,
  tooltipText,
  error,
  warning,
  showBrowse = false,
  browseType = 'folder',
  testConnection,
  onTest,
  icon,
  required = false,
  disabled = false,
  suffix,
}) => {
  const [showPassword, setShowPassword] = useState(false);
  const [localValue, setLocalValue] = useState(value ?? min ?? 0);

  const handleChange = (e) => {
    const val = type === 'checkbox' ? e.target.checked : e.target.value;
    if (type === 'range') {
      setLocalValue(val);
    }
    onChange(val);
  };

  const handleBrowse = async () => {
    try {
      const endpoint = browseType === 'file' ? '/api/v1/system/select-file' : '/api/v1/system/select-folder';
      const response = await fetch(endpoint, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ current_path: value || '' }),
      });
      if (response.ok) {
        const data = await response.json();
        if (data.path) onChange(data.path);
      }
    } catch (err) {
      console.error('Error selecting path:', err);
    }
  };

  const handleTest = async () => {
    if (onTest) {
      await onTest();
    } else if (testConnection) {
      await testConnection();
    }
  };

  const renderInput = () => {
    const inputClass = `form-input ${error ? 'has-error' : ''} ${warning ? 'has-warning' : ''}`;

    switch (type) {
      case 'range':
        return (
          <div className="input-with-range">
            <input
              type="range"
              className={inputClass}
              value={localValue}
              onChange={handleChange}
              min={min}
              max={max}
              step={step}
              disabled={disabled}
            />
            <span className="range-value">
              {localValue}{suffix || ''}
            </span>
          </div>
        );
      case 'password':
        return (
          <div className="password-input-wrapper">
            <input
              type={showPassword ? 'text' : 'password'}
              className={inputClass}
              value={value || ''}
              onChange={handleChange}
              placeholder={placeholder}
              disabled={disabled}
            />
            <button
              type="button"
              className="toggle-password"
              onClick={() => setShowPassword(!showPassword)}
              tabIndex={-1}
            >
              {showPassword ? '🙈' : '👁️'}
            </button>
          </div>
        );
      case 'checkbox':
        return (
          <label className="checkbox-wrapper">
            <input
              type="checkbox"
              checked={!!value}
              onChange={handleChange}
              disabled={disabled}
            />
            <span className="checkbox-label">{label}</span>
          </label>
        );
      case 'select':
        return (
          <select
            className={inputClass}
            value={value || ''}
            onChange={handleChange}
            disabled={disabled}
          >
            {options.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        );
      case 'textarea':
        return (
          <textarea
            className={inputClass}
            value={value || ''}
            onChange={handleChange}
            placeholder={placeholder}
            disabled={disabled}
            rows={3}
          />
        );
      default:
        if (showBrowse) {
          return (
            <div className="input-with-action">
              <input
                type={type}
                className={inputClass}
                value={value || ''}
                onChange={handleChange}
                placeholder={placeholder}
                disabled={disabled}
                min={min}
                max={max}
                step={step}
              />
              <button
                type="button"
                className="btn-action"
                onClick={handleBrowse}
                disabled={disabled}
              >
                {browseType === 'file' ? '📄' : '📁'}
              </button>
            </div>
          );
        }
        return (
          <input
            type={type}
            className={inputClass}
            value={value || ''}
            onChange={handleChange}
            placeholder={placeholder}
            disabled={disabled}
            min={min}
            max={max}
            step={step}
          />
        );
    }
  };

  return (
    <div className="config-field">
      <label className="field-label">
        {icon && <span className="label-icon">{icon}</span>}
        <span>{label}</span>
        {required && <span className="required-mark">*</span>}
        {tooltipText && (
          <span className="tooltip-trigger" title={tooltipText}>
            ?
          </span>
        )}
      </label>
      <div className="field-input-container">
        {renderInput()}
        {testConnection && (
          <button
            type="button"
            className="btn-test-connection"
            onClick={handleTest}
            disabled={disabled}
          >
            Test
          </button>
        )}
      </div>
      {error && (
        <div className="validation-badge validation-error">
          <span className="badge-icon">⚠️</span>
          <span className="badge-text">{error}</span>
        </div>
      )}
      {warning && !error && (
        <div className="validation-badge validation-warning">
          <span className="badge-icon">💡</span>
          <span className="badge-text">{warning}</span>
        </div>
      )}
      {helpText && <div className="field-help">{helpText}</div>}
    </div>
  );
};

export default ConfigField;
