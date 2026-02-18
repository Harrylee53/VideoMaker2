import React, { useState } from 'react';

// Tooltip component with help icon
const TooltipIcon = ({ tooltipKey, tooltipText, tooltipRecommended }) => {
  const [show, setShow] = useState(false);
  
  if (!tooltipKey && !tooltipText) return null;
  
  return (
    <span 
      className="tooltip-container" 
      style={{ position: 'relative', marginLeft: '8px', cursor: 'help' }}
      onMouseEnter={() => setShow(true)}
      onMouseLeave={() => setShow(false)}
      onFocus={() => setShow(true)}
      onBlur={() => setShow(false)}
      tabIndex={0}
      aria-label="Help tooltip"
      aria-describedby={tooltipKey ? `tooltip-${tooltipKey}` : undefined}
    >
      <span style={{ 
        display: 'inline-flex', 
        alignItems: 'center', 
        justifyContent: 'center',
        width: '16px', 
        height: '16px', 
        borderRadius: '50%', 
        backgroundColor: 'var(--primary-color, #6c757d)',
        color: 'white',
        fontSize: '10px',
        fontWeight: 'bold'
      }}>
        ?
      </span>
      {show && (
        <div style={{
          position: 'absolute',
          left: '100%',
          top: '50%',
          transform: 'translateY(-50%)',
          marginLeft: '10px',
          backgroundColor: 'var(--bg-color, #fff)',
          border: '1px solid var(--border-color, #dee2e6)',
          borderRadius: '4px',
          padding: '10px',
          width: '280px',
          zIndex: 1000,
          boxShadow: '0 4px 12px rgba(0,0,0,0.15)',
          fontSize: '12px',
          lineHeight: '1.4',
          whiteSpace: 'normal',
          wordWrap: 'break-word'
        }}>
          <div style={{ fontWeight: '500', marginBottom: '6px' }}>{tooltipText}</div>
          {tooltipRecommended && (
            <div style={{ color: 'var(--text-secondary, #6c757d)', fontSize: '11px' }}>
              <strong>Recommended:</strong> {tooltipRecommended}
            </div>
          )}
        </div>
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
  helpText,
  tooltipKey,
  tooltipText,
  tooltipRecommended,
  showBrowse = false,
  browseType = 'folder',
}) => {
  const [isBrowsing, setIsBrowsing] = useState(false);
  
  const handleChange = (e) => {
    const val = type === 'checkbox' ? e.target.checked : e.target.value;
    onChange(val);
  };
  
  const handleBrowse = async () => {
    setIsBrowsing(true);
    try {
      // Use browseType prop to choose endpoint (file vs folder)
      const endpoint = browseType === 'file' ? '/api/v1/system/select-file' : '/api/v1/system/select-folder';
      const response = await fetch(endpoint, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ current_path: value || '' }),
      });
      
      // Surface errors to user when response.ok is false
      if (!response.ok) {
        const errorData = await response.json().catch(() => ({}));
        console.error('Error selecting path:', errorData.message || response.statusText);
        alert(errorData.message || `Error: ${response.status}`);
        return;
      }
      
      const data = await response.json();
      if (data.path) {
        onChange(data.path);
      }
    } catch (err) {
      console.error('Error selecting path:', err);
      alert('Failed to select path. Please try again.');
    } finally {
      setIsBrowsing(false);
    }
  };

  const renderInput = () => {
    switch (type) {
      case 'select':
        return (
          <select
            className={`form-select ${error ? 'is-invalid' : ''}`}
            value={value || ''}
            onChange={handleChange}
          >
            {options && options.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        );
      case 'checkbox':
        return (
          <div className="form-check form-switch">
            <input
              className="form-check-input"
              type="checkbox"
              checked={!!value}
              onChange={handleChange}
            />
          </div>
        );
      case 'textarea':
        return (
          <textarea
            className={`form-control ${error ? 'is-invalid' : ''}`}
            value={value || ''}
            onChange={handleChange}
            placeholder={placeholder}
            rows={3}
          />
        );
      case 'color':
        return (
            <div className="d-flex align-items-center">
                <input
                    className="form-control form-control-color me-2"
                    type="color"
                    value={value || '#000000'}
                    onChange={handleChange}
                />
                <input
                    type="text"
                    className="form-control"
                    value={value || '#000000'}
                    onChange={handleChange}
                    style={{ width: '100px' }}
                />
            </div>
        )
      default:
        return (
          <div className={showBrowse ? 'd-flex' : ''}>
            <input
              className={`form-control ${error ? 'is-invalid' : ''}`}
              type={type || 'text'}
              value={value === undefined || value === null ? '' : value}
              onChange={handleChange}
              placeholder={placeholder}
              min={min}
              max={max}
              step={step}
              style={showBrowse ? { flex: 1 } : undefined}
            />
            {showBrowse && (
              <button
                type="button"
                className="btn btn-outline-secondary ms-2"
                onClick={handleBrowse}
                disabled={isBrowsing}
                style={{ whiteSpace: 'nowrap' }}
              >
                {isBrowsing ? '...' : 'Browse'}
              </button>
            )}
          </div>
        );
    }
  };

  return (
    <div className="mb-3">
      <label className="form-label d-flex justify-content-between">
        <span>
          {label}
          {(tooltipKey || tooltipText) && (
            <TooltipIcon 
              tooltipKey={tooltipKey}
              tooltipText={tooltipText}
              tooltipRecommended={tooltipRecommended}
            />
          )}
        </span>
        {helpText && <small className="text-muted">{helpText}</small>}
      </label>
      {renderInput()}
      {error && <div className="invalid-feedback d-block">{error}</div>}
    </div>
  );
};

export default ConfigInputField;
