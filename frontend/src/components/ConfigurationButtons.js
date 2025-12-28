import React from 'react';

const ConfigurationButtons = ({ 
  onReload, 
  onSave, 
  onImport, 
  onExport, 
  onSaveProfile, 
  onLoadProfile,
  isModified 
}) => {
  return (
    <div className="btn-toolbar mb-3" role="toolbar">
      <div className="btn-group me-2" role="group">
        <button type="button" className="btn btn-outline-secondary" onClick={onReload}>
          Reload Config
        </button>
        <button 
          type="button" 
          className="btn btn-primary" 
          onClick={onSave}
          disabled={!isModified}
        >
          Save Config
        </button>
      </div>
      
      <div className="btn-group me-2" role="group">
        <button type="button" className="btn btn-outline-secondary" onClick={onImport}>
          Import Config
        </button>
        <button type="button" className="btn btn-outline-secondary" onClick={onExport}>
          Export Config
        </button>
      </div>

      <div className="btn-group" role="group">
        <button type="button" className="btn btn-outline-primary" onClick={onSaveProfile}>
          Save Profile
        </button>
        <button type="button" className="btn btn-outline-primary" onClick={onLoadProfile}>
          Load Profile
        </button>
      </div>
    </div>
  );
};

export default ConfigurationButtons;
