import React, { useState } from 'react';

const ConfigSection = ({ title, children, onSave, isModified, isValid }) => {
  const [isCollapsed, setIsCollapsed] = useState(false);

  const handleSave = async () => {
    if (!onSave) return;

    try {
      const result = await onSave();
      if (result && result.success === false) {
        const message = result.error?.message || 'Failed to save section.';
        alert(message);
      }
    } catch (error) {
      alert(error?.message || 'Failed to save section.');
    }
  };

  return (
    <div className={`card mb-4 config-section ${isModified ? 'border-primary' : ''}`}>
      <div 
        className="card-header d-flex justify-content-between align-items-center" 
        style={{ cursor: 'pointer' }}
        onClick={() => setIsCollapsed(!isCollapsed)}
      >
        <h5 className="mb-0">
          {isCollapsed ? '▶' : '▼'} {title}
          {isModified && <span className="badge bg-primary ms-2">Modified</span>}
        </h5>
        <div onClick={(e) => e.stopPropagation()}>
          <button 
            className="btn btn-sm btn-outline-primary"
            onClick={handleSave}
            disabled={!isModified || !isValid}
          >
            Save Section
          </button>
        </div>
      </div>
      {!isCollapsed && (
        <div className="card-body">
          {children}
        </div>
      )}
    </div>
  );
};

export default ConfigSection;
