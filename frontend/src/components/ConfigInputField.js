import React, { useState, useEffect } from 'react';

const ICONS = {
  text: '📝',
  number: '🔢',
  select: '📋',
  checkbox: '☑️',
  password: '🔐',
  email: '📧',
  url: '🔗',
  color: '🎨',
  folder: '📁',
  file: '📄',
  search: '🔍',
  warning: '⚠️',
  check: '✓',
  times: '✕',
};

const TooltipIcon = ({ tooltipKey, tooltipText, tooltipRecommended, placement = 'right' }) => {
  const [show, setShow] = useState(false);
  
  if (!tooltipKey && !tooltipText) return null;
  
  const tooltipStyle = placement === 'bottom' ? {
    position: 'absolute',
    top: '100%',
    left: '0',
    marginTop: '8px',
  } : {
    position: 'absolute',
    left: '100%',
    top: '50%',
    transform: 'translateY(-50%)',
    marginLeft: '10px',
  };
  
  return (
    <span 
      className="tooltip-wrapper"
      style={{ position: 'relative', marginLeft: '8px', cursor: 'help' }}
      onMouseEnter={() => setShow(true)}
      onMouseLeave={() => setShow(false)}
      onFocus={() => setShow(true)}
      onBlur={() => setShow(false)}
      tabIndex={0}
      aria-label="Help"
      aria-describedby={tooltipKey ? `tooltip-${tooltipKey}` : undefined}
    >
      <span className="tooltip-trigger">?</span>
      {show && (
        <div className="tooltip-content" style={tooltipStyle}>
          <div className="tooltip-main">{tooltipText}</div>
          {tooltipRecommended && (
            <div className="tooltip-recommended">
              <span className="recommended-label">Recommended:</span> {tooltipRecommended}
            </div>
          )}
        </div>
      )}
    </span>
  );
};

const ValidationBadge = ({ error, warning }) => {
  if (!error && !warning) return null;
  
  return (
    <span className={`validation-badge ${error ? 'validation-error' : 'validation-warning'}`}>
      {error ? (
        <>
          <span className="badge-icon">⚠️</span>
          <span className="badge-text">{error}</span>
        </>
      ) : (
        <>
          <span className="badge-icon">💡</span>
          <span className="badge-text">{warning}</span>
        </>
      )}
    </span>
  );
};

const ConfigInputField = ({
  label,
  type,
  value,
  onChange,
  placeholder,
  options,
  min,
  max,
  step,
  error,
  warning,
  helpText,
  tooltipKey,
  tooltipText,
  tooltipRecommended,
  showBrowse = false,
  browseType = 'folder',
  icon,
  required = false,
  disabled = false,
  autoFocus = false,
  testConnection,
  isValidating,
  onValidateComplete,
}) => {
  const [isBrowsing, setIsBrowsing] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  
  useEffect(() => {
    if (error || warning) {
      const timer = setTimeout(() => {
        if (onValidateComplete) onValidateComplete();
      }, 5000);
      return () => clearTimeout(timer);
    }
  }, [error, warning, onValidateComplete]);
  
  const handleChange = (e) => {
    const val = type === 'checkbox' ? e.target.checked : e.target.value;
    onChange(val);
  };
  
  const handleBrowse = async () => {
    setIsBrowsing(true);
    try {
      const endpoint = browseType === 'file' ? '/api/v1/system/select-file' : '/api/v1/system/select-folder';
      const response = await fetch(endpoint, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ current_path: value || '' }),
      });
      
      if (!response.ok) {
        const errorData = await response.json().catch(() => ({}));
        console.error('Error selecting path:', errorData.message || response.statusText);
        alert(errorData.message || `Error: ${response.status}`);
        return;
      }
      
      const data = await response.json();
      if (data.path) onChange(data.path);
    } catch (err) {
      console.error('Error selecting path:', err);
      alert('Failed to select path. Please try again.');
    } finally {
      setIsBrowsing(false);
    }
  };

  const handleTestConnection = async () => {
    if (!testConnection) return;
    
    try {
      const result = await testConnection();
      if (result.success) {
        alert('Connection successful! ✓');
      } else {
        alert(`Connection failed: ${result.message || 'Unknown error'}`);
      }
    } catch (err) {
      alert(`Connection error: ${err.message}`);
    }
  };
  
  const getFieldIcon = () => {
    if (icon) return ICONS[icon] || icon;
    return ICONS[type] || '📋';
  };
  
  const inputId = `field-${label?.replace(/\s+/g, '-').toLowerCase()}-${Math.random().toString(36).substr(2, 9)}`;
  
  const renderInput = () => {
    const commonProps = {
      id: inputId,
      className: `form-input ${error ? 'has-error' : ''} ${warning ? 'has-warning' : ''}`,
      value: value === undefined || value === null ? '' : value,
      onChange: handleChange,
      placeholder,
      disabled,
      autoFocus,
    };
    
    switch (type) {
      case 'select':
        return (
          <select {...commonProps}>
            {options && options.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        );
      case 'checkbox':
        return (
          <label className="checkbox-wrapper">
            <input type="checkbox" {...commonProps} checked={!!value} />
            <span className="checkbox-slider"></span>
            <span className="checkbox-label">{value ? 'Enabled' : 'Disabled'}</span>
          </label>
        );
      case 'textarea':
        return (
          <textarea
            {...commonProps}
            rows={3}
            style={{ resize: 'vertical', minHeight: '80px' }}
          />
        );
      case 'color':
        return (
          <div className="color-input-wrapper">
            <input
              type="color"
              className="form-control-color"
              value={value || '#000000'}
              onChange={handleChange}
            />
            <input
              type="text"
              {...commonProps}
              className="form-control color-text"
              style={{ width: '100px' }}
            />
          </div>
        );
      case 'password':
        return (
          <div className="password-input-wrapper">
            <input
              type={showPassword ? 'text' : 'password'}
              {...commonProps}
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
      default:
        return (
          <div className={showBrowse ? 'input-with-action' : ''}>
            <input
              type={type || 'text'}
              {...commonProps}
              min={min}
              max={max}
              step={step}
            />
            {showBrowse && (
              <button
                type="button"
                className="btn-action"
                onClick={handleBrowse}
                disabled={isBrowsing}
              >
                {isBrowsing ? '...' : '📁'}
              </button>
            )}
          </div>
        );
    }
  };
  
  return (
    <div className={`config-field ${error ? 'field-error' : ''} ${disabled ? 'field-disabled' : ''}`}>
      <label className="field-label" htmlFor={inputId}>
        <span className="label-icon">{getFieldIcon()}</span>
        <span className="label-text">{label}</span>
        {required && <span className="required-mark">*</span>}
        {(tooltipKey || tooltipText) && (
          <TooltipIcon 
            tooltipKey={tooltipKey}
            tooltipText={tooltipText}
            tooltipRecommended={tooltipRecommended}
          />
        )}
      </label>
      
      <div className="field-input-container">
        {renderInput()}
        {testConnection && (
          <button
            type="button"
            className="btn-test-connection"
            onClick={handleTestConnection}
            disabled={isValidating}
          >
            {isValidating ? '⏳' : '🔗'} Test
          </button>
        )}
      </div>
      
      <ValidationBadge error={error} warning={warning} />
      {helpText && <div className="field-help">{helpText}</div>}
    </div>
  );
};

export default ConfigInputField;