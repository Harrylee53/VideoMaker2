import React from 'react';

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
}) => {
  const handleChange = (e) => {
    const val = type === 'checkbox' ? e.target.checked : e.target.value;
    onChange(val);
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
          <input
            className={`form-control ${error ? 'is-invalid' : ''}`}
            type={type || 'text'}
            value={value === undefined || value === null ? '' : value}
            onChange={handleChange}
            placeholder={placeholder}
            min={min}
            max={max}
            step={step}
          />
        );
    }
  };

  return (
    <div className="mb-3">
      <label className="form-label d-flex justify-content-between">
        <span>{label}</span>
        {helpText && <small className="text-muted">{helpText}</small>}
      </label>
      {renderInput()}
      {error && <div className="invalid-feedback d-block">{error}</div>}
    </div>
  );
};

export default ConfigInputField;
