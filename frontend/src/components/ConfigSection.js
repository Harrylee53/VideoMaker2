import React, { useState } from 'react';

const SECTION_ICONS = {
  'APP SETTINGS': '⚙️',
  'TTS SETTINGS': '🎤',
  'BACKGROUND SETTINGS': '🎬',
  'PATHS': '📁',
  'COMPILATIONS': '🎥',
  'REDDIT CREDENTIALS': '📱',
  'UPLOAD PLATFORMS': '📤',
  'EDGE TTS': '🗣️',
  'OPENROUTER': '🔗',
  'PEXELS': '🖼️',
  'PIXABAY': '🖼️',
  'FFMPEG': '⚡',
  'AI TEXT': '🤖',
  'VIDEO QUALITY': '🎞️',
  'AUDIO MIXING': '🔊',
};

const ConfigSection = ({ 
  title, 
  children, 
  onSave, 
  isModified, 
  isValid,
  icon,
  description,
  badge,
  collapsedByDefault = false,
  onCollapse,
  collapsible = true,
}) => {
  const [isCollapsed, setIsCollapsed] = useState(collapsedByDefault);
  const [isSaving, setIsSaving] = useState(false);
  const [showSaveConfirm, setShowSaveConfirm] = useState(false);

  const handleSave = async () => {
    if (!onSave) return;
    
    setShowSaveConfirm(false);
    setIsSaving(true);
    
    try {
      const result = await onSave();
      if (result && result.success === false) {
        const message = result.error?.message || 'Failed to save section.';
        alert(message);
      }
    } catch (error) {
      alert(error?.message || 'Failed to save section.');
    } finally {
      setIsSaving(false);
    }
  };

  const handleToggle = () => {
    if (!collapsible) return;
    setIsCollapsed(!isCollapsed);
    if (onCollapse) onCollapse(!isCollapsed);
  };

  const getIcon = () => {
    if (icon) return icon;
    return SECTION_ICONS[title] || '⚙️';
  };

  return (
    <div className={`config-section-card ${isModified ? 'has-modifications' : ''} ${isCollapsed ? 'is-collapsed' : ''}`}>
      <div 
        className="section-header"
        onClick={handleToggle}
        role="button"
        tabIndex={0}
        aria-expanded={!isCollapsed}
      >
        <div className="header-left">
          <span className="section-icon">{getIcon()}</span>
          <div className="header-content">
            <h3 className="section-title">
              {isCollapsed ? '▶' : '▼'} {title}
            </h3>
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
          {collapsible && (
            <span className="collapse-icon">
              {isCollapsed ? '▼' : '▲'}
            </span>
          )}
        </div>
      </div>
      
      {!isCollapsed && (
        <div className="section-body">
          {children}
          
          <div className="section-actions">
            {showSaveConfirm ? (
              <div className="save-confirm">
                <span>Save changes to {title}?</span>
                <div className="confirm-buttons">
                  <button 
                    className="btn-cancel"
                    onClick={() => setShowSaveConfirm(false)}
                    disabled={isSaving}
                  >
                    Cancel
                  </button>
                  <button 
                    className="btn-confirm"
                    onClick={handleSave}
                    disabled={isSaving}
                  >
                    {isSaving ? 'Saving...' : 'Confirm'}
                  </button>
                </div>
              </div>
            ) : (
              <button 
                className={`btn-save-section ${isModified ? 'visible' : ''}`}
                onClick={() => setShowSaveConfirm(true)}
                disabled={!isModified || !isValid || isSaving}
              >
                <span>💾</span>
                <span>Save {title}</span>
              </button>
            )}
          </div>
        </div>
      )}
    </div>
  );
};

export default ConfigSection;