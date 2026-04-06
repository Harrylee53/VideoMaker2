import React, { useState } from 'react';

const ApiKeyField = ({
  label,
  value,
  onChange,
  onTest,
  testEndpoint,
  status,
  placeholder = 'Enter API key...',
  helpText
}) => {
  const [showKey, setShowKey] = useState(false);
  const [isTesting, setIsTesting] = useState(false);

  const handleTest = async () => {
    if (!onTest) return;
    setIsTesting(true);
    try {
      await onTest(value, testEndpoint);
    } finally {
      setIsTesting(false);
    }
  };

  const handleCopy = async () => {
    if (value) {
      await navigator.clipboard.writeText(value);
    }
  };

  const getStatusClass = () => {
    switch (status) {
      case 'valid':
        return 'api-key-status status-valid';
      case 'invalid':
        return 'api-key-status status-invalid';
      default:
        return 'api-key-status status-not-set';
    }
  };

  const getStatusText = () => {
    switch (status) {
      case 'valid':
        return '✓ Connected';
      case 'invalid':
        return '✕ Invalid';
      default:
        return 'Not set';
    }
  };

  return (
    <div className="config-field">
      <label className="field-label">{label}</label>
      <div className="field-input-container">
        <div className="password-input-wrapper">
          <input
            type={showKey ? 'text' : 'password'}
            className="form-input api-key-field"
            value={value || ''}
            onChange={(e) => onChange(e.target.value)}
            placeholder={placeholder}
          />
          <button
            type="button"
            className="toggle-password"
            onClick={() => setShowKey(!showKey)}
          >
            {showKey ? '🙈' : '👁'}
          </button>
        </div>
        {value && (
          <button
            type="button"
            className="btn-copy"
            onClick={handleCopy}
          >
            📋
          </button>
        )}
        {onTest && (
          <button
            type="button"
            className="btn-test-connection"
            onClick={handleTest}
            disabled={isTesting}
          >
            {isTesting ? 'Testing...' : 'Test'}
          </button>
        )}
      </div>
      <div className={getStatusClass()}>
        {getStatusText()}
      </div>
      {helpText && <div className="field-help">{helpText}</div>}
    </div>
  );
};

export default ApiKeyField;
