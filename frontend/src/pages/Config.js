import React from 'react';

const Config = () => {
  return (
    <div>
      <div className="page-header">
        <h1 className="page-title">Configuration</h1>
        <p className="page-description">Configure application settings and preferences</p>
      </div>

      <div className="card">
        <div style={{ padding: '48px', textAlign: 'center' }}>
          <div className="text-secondary">Configuration page</div>
          <div className="text-secondary" style={{ fontSize: '0.875rem', marginTop: '8px' }}>
            Manage your application configuration settings here
          </div>
        </div>
      </div>
    </div>
  );
};

export default Config;

