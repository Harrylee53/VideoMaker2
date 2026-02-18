import React, { useState, useEffect } from 'react';
import Modal from './Modal';
import { getPlatformTutorial } from '../utils/platformTutorials';

/**
 * PlatformCredentialsModal - Modal for entering credentials for each platform
 */
const PlatformCredentialsModal = ({ 
  isOpen, 
  onClose, 
  platform, 
  credentials = {},
  onSave, 
  isLoading,
  isEditing 
}) => {
  const tutorial = getPlatformTutorial(platform);
  const [formData, setFormData] = useState({});
  const [errors, setErrors] = useState({});

  useEffect(() => {
    if (isOpen && tutorial) {
      // Initialize form with existing credentials or defaults
      const initialData = {};
      tutorial.credentials.forEach((cred) => {
        initialData[cred.key] = credentials[cred.key] || cred.default || '';
      });
      setFormData(initialData);
      setErrors({});
    }
  }, [isOpen, platform, tutorial, credentials]);

  const handleChange = (key, value) => {
    setFormData((prev) => ({
      ...prev,
      [key]: value,
    }));
    
    // Clear error when user types
    if (errors[key]) {
      setErrors((prev) => ({
        ...prev,
        [key]: null,
      }));
    }
  };

  const validate = () => {
    if (!tutorial) return false;
    
    const newErrors = {};
    tutorial.credentials.forEach((cred) => {
      if (cred.required && !formData[cred.key]?.trim()) {
        newErrors[cred.key] = `${cred.label} is required`;
      }
    });
    
    setErrors(newErrors);
    return Object.keys(newErrors).length === 0;
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    
    if (!validate()) {
      return;
    }
    
    onSave(platform, formData);
  };

  if (!tutorial) {
    return null;
  }

  const { title, icon, color } = tutorial;

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title={
        <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
          <span style={{ fontSize: '1.5rem' }}>{icon}</span>
          <span>{isEditing ? 'Edit' : 'Connect'} {title}</span>
        </div>
      }
      footer={
        <div style={{ display: 'flex', gap: '12px', justifyContent: 'flex-end' }}>
          <button 
            type="button"
            className="btn btn-secondary" 
            onClick={onClose}
            disabled={isLoading}
          >
            Cancel
          </button>
          <button 
            className="btn btn-primary" 
            onClick={handleSubmit}
            disabled={isLoading}
            style={{ 
              background: color,
              borderColor: color,
            }}
          >
            {isLoading ? 'Saving...' : 'Save Credentials'}
          </button>
        </div>
      }
    >
      <form onSubmit={handleSubmit}>
        <div style={{ padding: 'var(--spacing-md)' }}>
          {/* Auth Type Badge */}
          <div style={{ marginBottom: '20px' }}>
            <span 
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: '6px',
                padding: '6px 12px',
                borderRadius: '16px',
                fontSize: '0.75rem',
                fontWeight: 600,
                background: 'var(--bg-hover)',
                color: 'var(--text-secondary)',
              }}
            >
              🔐 Auth Type: {tutorial.authType === 'oauth2' ? 'OAuth2' : 'Session-Based'}
            </span>
          </div>

          {/* Prerequisites Warning */}
          {tutorial.prerequisites && tutorial.prerequisites.length > 0 && (
            <div 
              style={{
                padding: '12px',
                borderRadius: 'var(--radius-md)',
                background: 'var(--warning-bg, #fff3cd)',
                color: 'var(--warning-color, #856404)',
                marginBottom: '20px',
                fontSize: '0.875rem',
              }}
            >
              <strong>⚠️ Prerequisites:</strong>
              <ul style={{ margin: '8px 0 0 20px', padding: 0 }}>
                {tutorial.prerequisites.map((prereq, idx) => (
                  <li key={idx}>{prereq.message}</li>
                ))}
              </ul>
            </div>
          )}

          {/* Requirements */}
          {tutorial.requirements && tutorial.requirements.length > 0 && (
          <div style={{ marginBottom: '20px' }}>
            <h4 style={{ marginBottom: '12px', fontSize: '0.875rem', fontWeight: 600 }}>
              Requirements:
            </h4>
            <ul style={{ margin: 0, paddingLeft: '20px', fontSize: '0.875rem', color: 'var(--text-secondary)' }}>
              {tutorial.requirements.map((req, idx) => (
                <li key={idx} style={{ marginBottom: '4px' }}>{req}</li>
              ))}
            </ul>
          </div>
          )}

          {/* Credentials Fields */}
          <div style={{ marginBottom: '20px' }}>
            <h4 style={{ marginBottom: '12px', fontSize: '0.875rem', fontWeight: 600 }}>
              Credentials:
            </h4>
            
            {tutorial.credentials.map((cred) => (
              <div key={cred.key} className="form-group">
                <label htmlFor={`cred-${cred.key}`} className="form-label">
                  {cred.label}
                  {cred.required && <span style={{ color: 'var(--danger-color, #dc3545)' }}> *</span>}
                </label>
                <input
                  id={`cred-${cred.key}`}
                  className="input"
                  type={cred.type}
                  value={formData[cred.key] || ''}
                  onChange={(e) => handleChange(cred.key, e.target.value)}
                  placeholder={cred.default || `Enter ${cred.label.toLowerCase()}`}
                  disabled={isLoading}
                  style={{
                    borderColor: errors[cred.key] ? 'var(--danger-color, #dc3545)' : undefined,
                  }}
                />
                {errors[cred.key] && (
                  <div style={{ color: 'var(--danger-color, #dc3545)', fontSize: '0.75rem', marginTop: '4px' }}>
                    {errors[cred.key]}
                  </div>
                )}
              </div>
            ))}
          </div>

          {/* Notes */}
          {tutorial.notes && tutorial.notes.length > 0 && (
            <div 
              style={{
                padding: '12px',
                borderRadius: 'var(--radius-md)',
                background: 'var(--info-bg, #e7f3ff)',
                fontSize: '0.875rem',
              }}
            >
              <strong>📝 Notes:</strong>
              <ul style={{ margin: '8px 0 0 20px', padding: 0 }}>
                {tutorial.notes.map((note, idx) => (
                  <li key={idx} style={{ marginBottom: '4px' }}>{note}</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      </form>
    </Modal>
  );
};

export default PlatformCredentialsModal;
