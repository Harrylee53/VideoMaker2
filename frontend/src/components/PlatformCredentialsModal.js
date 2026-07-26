import React, { useEffect, useState } from 'react';
import Modal from './Modal';
import { getPlatformTutorial } from '../utils/platformTutorials';

const PlatformCredentialsModal = ({
  isOpen,
  onClose,
  platform,
  credentials = {},
  accountName = '',
  onSave,
  isLoading,
  isEditing,
}) => {
  const tutorial = getPlatformTutorial(platform);
  const [formData, setFormData] = useState({});
  const [name, setName] = useState('');
  const [errors, setErrors] = useState({});

  useEffect(() => {
    if (!isOpen || !tutorial) return;
    const initialData = {};
    tutorial.credentials.forEach((credential) => {
      initialData[credential.key] = credentials[credential.key] || credential.default || '';
    });
    setFormData(initialData);
    setName(accountName || 'Default');
    setErrors({});
  }, [accountName, credentials, isOpen, tutorial]);

  if (!tutorial) return null;

  const updateCredential = (key, value) => {
    setFormData((current) => ({ ...current, [key]: value }));
    if (errors[key]) setErrors((current) => ({ ...current, [key]: null }));
  };

  const submit = (event) => {
    event.preventDefault();
    const nextErrors = {};
    if (!name.trim()) nextErrors.accountName = 'Account name is required';
    tutorial.credentials.forEach((credential) => {
      if (credential.required && !isEditing && !formData[credential.key]?.trim()) {
        nextErrors[credential.key] = `${credential.label} is required`;
      }
    });
    setErrors(nextErrors);
    if (Object.keys(nextErrors).length === 0) onSave(platform, formData, name.trim());
  };

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title={(
        <div style={{ alignItems: 'center', display: 'flex', gap: '10px' }}>
          <span className="platform-card-mark" style={{ '--platform-color': tutorial.color, width: '2.4rem' }}>{tutorial.shortLabel}</span>
          <span>{isEditing ? 'Edit' : 'Add'} {tutorial.title} account</span>
        </div>
      )}
      footer={(
        <div style={{ display: 'flex', gap: '12px', justifyContent: 'flex-end' }}>
          <button type="button" className="btn btn-secondary" onClick={onClose} disabled={isLoading}>Cancel</button>
          <button type="button" className="btn btn-primary" onClick={submit} disabled={isLoading} style={{ background: tutorial.color, borderColor: tutorial.color }}>
            {isLoading ? 'Saving...' : 'Save account'}
          </button>
        </div>
      )}
    >
      <form onSubmit={submit} className="platform-account-form">
        <p>Name this destination so it is easy to identify when publishing. Use the setup guide for platform-specific details.</p>
        <div className="form-group">
          <label htmlFor="platform-account-name" className="form-label">Account name *</label>
          <input id="platform-account-name" className="input" value={name} onChange={(event) => setName(event.target.value)} placeholder="Main channel" disabled={isLoading} />
          {errors.accountName && <small className="platform-field-error">{errors.accountName}</small>}
        </div>
        <h4>{platform === 'tiktok' ? 'Local browser profile' : (isEditing ? 'Update credentials (optional)' : 'Credentials')}</h4>
        {tutorial.credentials.map((credential) => (
          <div key={credential.key} className="form-group">
            <label htmlFor={`cred-${credential.key}`} className="form-label">{credential.label}{credential.required && !isEditing ? ' *' : ''}</label>
            <input
              id={`cred-${credential.key}`}
              className="input"
              type={credential.type}
              value={formData[credential.key] || ''}
              onChange={(event) => updateCredential(credential.key, event.target.value)}
              placeholder={isEditing ? 'Leave blank to keep the saved value' : `Enter ${credential.label.toLowerCase()}`}
              disabled={isLoading}
              aria-invalid={Boolean(errors[credential.key])}
            />
            {errors[credential.key] && <small className="platform-field-error">{errors[credential.key]}</small>}
          </div>
        ))}
        <div className="platform-secret-note"><strong>Private by design:</strong> saved account details are write-only. TikTok browser login data stays in its local profile.</div>
      </form>
    </Modal>
  );
};

export default PlatformCredentialsModal;
