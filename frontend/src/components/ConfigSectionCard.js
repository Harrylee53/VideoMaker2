import React, { useState } from 'react';
import '../styles/configuration.css';

const ConfigSectionCard = ({
  title,
  icon,
  description,
  children,
  onSave,
  isModified,
  isValid,
  collapsedByDefault = false,
  badge,
  sectionKey,
  onReset,
}) => {
  const [isCollapsed, setIsCollapsed] = useState(collapsedByDefault);
  const [isSaving, setIsSaving] = useState(false);
  const [showSaveConfirm, setShowSaveConfirm] = useState(false);

  const handleSave = async () => {
    if (!onSave) return;
    setIsSaving(true);
    try {
      await onSave();
    } finally {
      setIsSaving(false);
      setShowSaveConfirm(true);
      setTimeout(() => setShowSaveConfirm(false), 2000);
    }
  };

  const handleToggle = () => {
    setIsCollapsed((prev) => !prev);
  };

  const handleReset = () => {
    if (onReset) {
      onReset();
    }
  };

  return (
    <div
      className={`config-section-card ${isModified ? 'has-modifications' : ''} ${isCollapsed ? 'is-collapsed' : ''}`}
      data-section={sectionKey}
    >
      <div className="section-header" onClick={handleToggle}>
        <div className="header-left">
          {icon && <span className="section-icon">{icon}</span>}
          <div className="header-content">
            <h3 className="section-title">{title}</h3>
            {description && <p className="section-description">{description}</p>}
          </div>
        </div>
        <div className="header-right">
          {badge && <span className="section-badge">{badge}</span>}
          {isModified && (
            <span className="modified-indicator">
              <span className="dot"></span>
              <span className="text">Modified</span>
            </span>
          )}
          <span className="collapse-icon">{isCollapsed ? '▼' : '▲'}</span>
        </div>
      </div>
      {!isCollapsed && (
        <>
          <div className="section-body">{children}</div>
          {(onSave || onReset) && (
            <div className="section-actions">
              {onReset && (
                <button className="btn-cancel" onClick={handleReset}>
                  Reset
                </button>
              )}
              {onSave && (
                <button
                  className="btn-save-section"
                  onClick={handleSave}
                  disabled={isSaving}
                >
                  {isSaving ? 'Saving...' : 'Save Changes'}
                </button>
              )}
            </div>
          )}
          {showSaveConfirm && (
            <div className="save-confirm">
              <div className="confirm-buttons">
                <span>Settings saved successfully!</span>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
};

export default ConfigSectionCard;
