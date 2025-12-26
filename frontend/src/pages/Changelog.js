import React from 'react';

const Changelog = () => {
  return (
    <div>
      <div className="page-header">
        <h1 className="page-title">Changelog</h1>
        <p className="page-description">Browse generated markdown changelogs (Phase 3 wiring)</p>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'minmax(260px, 1fr) 2fr', gap: '16px' }}>
        <div className="card">
          <div className="card-header">
            <h3 className="card-title">Files</h3>
          </div>
          <div className="text-secondary">Changelog list will be loaded from /changelogs.</div>
        </div>

        <div className="card">
          <div className="card-header">
            <h3 className="card-title">Preview</h3>
          </div>
          <div className="text-secondary">Select a file to preview it here.</div>
        </div>
      </div>
    </div>
  );
};

export default Changelog;
